"""End-to-end: catalog CSV in, 252-column delivery CSV out."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from services.evidence_service.repository import run_extraction
from shared.db.models import DocumentRow, ProjectRow
from shared.delivery_format import DELIVERY_COLUMNS

SEED = Path(__file__).resolve().parents[3] / "seed_data" / "Unihack_ Sample Dataset - Input.csv"

# A trimmed feed keeps the module suite fast while covering every branch:
# a resolvable brand, a distributor row, and an unclassifiable row.
SAMPLE_CSV = b"""Mfg_Part_Num,Part_Desc,E1_Brand,Unilog_Brand,DIB_Brand,Part_Manuf
DCB518ASTS06G,"DCB518ASTS06G Diablo 1/2""x18"" - Sanding Belt 6pc",-- Unbranded --,-- No Unilog Brand --,-- No DIB Brand --,Freud Inc (2435)
WDTS7024RZ,WDTS7024RZ Dishwasher SS - Display Only,-- Unbranded --,-- No Unilog Brand --,-- No DIB Brand --,Appliance Dealers Cooperative (APPDE)
564922,564922 60W Led BA11 50k 3pk,-- Unbranded --,-- No Unilog Brand --,Philips,Phillips Lighting (5831)
D519127,D519127 Heater Kit,-- Unbranded --,-- No Unilog Brand --,-- No DIB Brand --,-
"""

PROJECT_ID = "prj-cat-api"
DOC_ID = "doc-cat-api"


@pytest.fixture
def seeded_catalog(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> str:
    project = ProjectRow(
        id=PROJECT_ID,
        name="Unihack delivery format",
        goal="technical_quotation",
        category="physical_product",
        status="draft",
    )
    doc = DocumentRow(
        id=DOC_ID,
        project_id=PROJECT_ID,
        filename="feed.csv",
        type="catalog",
        status="processing",
        content_hash="sample",
        storage_key="sample-key",
        uploaded_at=datetime.now(timezone.utc),
    )
    db_session.add(project)
    db_session.add(doc)
    db_session.commit()

    monkeypatch.setattr(
        "services.evidence_service.repository._read_pdf_bytes",
        lambda _key: SAMPLE_CSV,
    )
    run_extraction(db_session, project)
    return PROJECT_ID


# --- catalog API -----------------------------------------------------------


def test_catalog_lines_are_served_with_a_summary(
    evidence_client: TestClient, seeded_catalog: str
) -> None:
    response = evidence_client.get(f"/api/projects/{seeded_catalog}/catalog/lines")
    assert response.status_code == 200
    body = response.json()

    assert body["total"] == 4
    assert body["summary"]["total"] == 4
    assert body["summary"]["columnCount"] == 252
    assert body["summary"]["classified"] == 3
    assert body["summary"]["unclassified"] == 1
    assert len(body["lines"]) == 4


def test_each_line_carries_values_provenance_and_withheld_reasons(
    evidence_client: TestClient, seeded_catalog: str
) -> None:
    body = evidence_client.get(f"/api/projects/{seeded_catalog}/catalog/lines").json()
    line = next(item for item in body["lines"] if item["mfgPartNum"] == "WDTS7024RZ")

    assert line["classpath"].endswith("Built-In Dishwashers")
    assert line["brandName"] == "Whirlpool®"
    assert line["values"]["Fine"] == "Dishwashers"
    assert line["provenance"]["Classpath"]["source"].startswith("classify.")
    # A blank that is explained, not just absent.
    assert line["values"]["UNSPSC"] == ""
    assert "UNSPSC" in line["withheld"]


def test_an_unclassifiable_row_says_so_rather_than_guessing(
    evidence_client: TestClient, seeded_catalog: str
) -> None:
    body = evidence_client.get(f"/api/projects/{seeded_catalog}/catalog/lines").json()
    line = next(item for item in body["lines"] if item["mfgPartNum"] == "D519127")

    assert line["status"] == "unclassified"
    assert line["classpath"] is None
    assert line["values"]["SHORT_DESC"] == ""
    assert "Classpath" in line["withheld"]
    assert line["notes"]


def test_catalog_lines_page(evidence_client: TestClient, seeded_catalog: str) -> None:
    body = evidence_client.get(
        f"/api/projects/{seeded_catalog}/catalog/lines", params={"offset": 1, "limit": 2}
    ).json()

    assert len(body["lines"]) == 2
    assert body["total"] == 4
    # Summary stays whole-project even on a partial page.
    assert body["summary"]["total"] == 4


def test_catalog_lines_filter_by_status(
    evidence_client: TestClient, seeded_catalog: str
) -> None:
    body = evidence_client.get(
        f"/api/projects/{seeded_catalog}/catalog/lines", params={"status": "unclassified"}
    ).json()

    assert body["total"] == 1
    assert body["lines"][0]["mfgPartNum"] == "D519127"


def test_catalog_lines_404_on_unknown_project(evidence_client: TestClient) -> None:
    assert evidence_client.get("/api/projects/nope/catalog/lines").status_code == 404


def test_enrich_endpoint_recomputes_and_is_idempotent(
    evidence_client: TestClient, seeded_catalog: str
) -> None:
    first = evidence_client.post(f"/api/projects/{seeded_catalog}/catalog/enrich")
    assert first.status_code == 200
    second = evidence_client.post(f"/api/projects/{seeded_catalog}/catalog/enrich")

    assert first.json() == second.json()
    assert first.json()["total"] == 4


# --- delivery CSV ----------------------------------------------------------


def _generate(generation_client: TestClient, project_id: str):
    return generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "delivery_format"}
    )


def test_delivery_csv_has_252_columns_and_one_row_per_part(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    created = _generate(generation_client, seeded_catalog)
    assert created.status_code == 200
    artifact = created.json()
    assert artifact["status"] == "generated"

    download = generation_client.get(artifact["downloadUrl"])
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("text/csv")

    rows = list(csv.reader(StringIO(download.text)))
    assert rows[0] == list(DELIVERY_COLUMNS)
    assert len(rows) == 5  # header + 4 parts
    assert all(len(row) == 252 for row in rows)


def test_delivery_csv_carries_the_enrichment(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    artifact = _generate(generation_client, seeded_catalog).json()
    text = generation_client.get(artifact["downloadUrl"]).text
    rows = {row["Mfg_Part_Num"]: row for row in csv.DictReader(StringIO(text))}

    dishwasher = rows["WDTS7024RZ"]
    assert dishwasher["Classpath"].endswith("Built-In Dishwashers")
    assert dishwasher["BRAND_NAME"] == "Whirlpool®"
    assert dishwasher["ATTRIBUTE_LABEL 1"] == "Series"
    assert dishwasher["Product Name"] == "Dishwasher"


def test_withheld_columns_are_empty_in_the_delivered_file(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    """Whatever the pipeline declined to source must not appear in the export."""
    artifact = _generate(generation_client, seeded_catalog).json()
    text = generation_client.get(artifact["downloadUrl"]).text

    for row in csv.DictReader(StringIO(text)):
        for column in ("UNSPSC", "UPC", "GTIN", "List Price", "Country Of Origin"):
            assert row[column] == ""


def test_unclassified_rows_still_ship_with_their_feed_columns(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    """Dropping a row would silently shorten the client's file."""
    artifact = _generate(generation_client, seeded_catalog).json()
    text = generation_client.get(artifact["downloadUrl"]).text
    rows = {row["Mfg_Part_Num"]: row for row in csv.DictReader(StringIO(text))}

    assert "D519127" in rows
    assert rows["D519127"]["Part_Desc"] == "D519127 Heater Kit"
    assert rows["D519127"]["Classpath"] == ""


def test_qa_notes_report_what_needs_attention(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    notes = _generate(generation_client, seeded_catalog).json()["qaNotes"]
    assert any("4 catalog rows exported" in note for note in notes)
    assert any("could not be classified" in note for note in notes)


def test_generating_with_no_catalog_rows_is_blocked_not_faked(
    generation_client: TestClient, db_session: Session
) -> None:
    project = ProjectRow(
        id="prj-empty-cat",
        name="Empty",
        goal="technical_quotation",
        category="physical_product",
        status="draft",
    )
    db_session.add(project)
    db_session.commit()

    artifact = _generate(generation_client, "prj-empty-cat").json()
    assert artifact["status"] == "qa_failed"
    assert artifact["downloadUrl"] is None
    assert any("No catalog rows" in note for note in artifact["qaNotes"])


def test_regenerating_replaces_rather_than_accumulates(
    generation_client: TestClient, seeded_catalog: str
) -> None:
    _generate(generation_client, seeded_catalog)
    _generate(generation_client, seeded_catalog)

    outputs = generation_client.get(f"/api/projects/{seeded_catalog}/outputs").json()
    delivery = [o for o in outputs if o["type"] == "delivery_format"]
    assert len(delivery) == 1


def test_full_seed_feed_enriches_every_row(db_session: Session, monkeypatch) -> None:
    """The real 1,000-row feed, end to end, with no row lost."""
    project = ProjectRow(
        id="prj-cat-full",
        name="Unihack full feed",
        goal="technical_quotation",
        category="physical_product",
        status="draft",
    )
    doc = DocumentRow(
        id="doc-cat-full",
        project_id=project.id,
        filename=SEED.name,
        type="catalog",
        status="processing",
        content_hash="seed-full",
        storage_key="seed-full-key",
        uploaded_at=datetime.now(timezone.utc),
    )
    db_session.add(project)
    db_session.add(doc)
    db_session.commit()

    monkeypatch.setattr(
        "services.evidence_service.repository._read_pdf_bytes",
        lambda _key: SEED.read_bytes(),
    )
    run_extraction(db_session, project)

    from services.evidence_service.catalog_repository import summarize

    summary = summarize(db_session, project.id)
    assert summary.total == 1000
    # Classification is rule-based here; hold the line it currently clears so a
    # regression in the taxonomy shows up as a failing test.
    assert summary.classified >= 800
    assert summary.brand_resolved >= 800
