from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO

from shared.delivery_format import DELIVERY_COLUMNS
from shared.output_format import (
    PDF_GOALS,
    content_type_for_goal,
    format_for_goal,
    output_filename,
    render_artifact,
)
from shared.output_render import RenderContext, RenderCatalogProduct, RenderField


NOW = datetime(2026, 8, 17, 12, 0, tzinfo=timezone.utc)

GOALS = (
    "product_configuration",
    "bom_generation",
    "technical_quotation",
    "product_datasheet",
    "installation_package",
    "replacement_recommendation",
    "rfq_response",
)


def _context(goal: str = "product_datasheet", **kwargs) -> RenderContext:
    return RenderContext(
        project_id=kwargs.pop("project_id", "prj-1"),
        project_name=kwargs.pop("project_name", "Meridian MFC-GV-100 Gate Valve"),
        goal=goal,
        category=kwargs.pop("category", "valves"),
        generated_at=NOW,
        **kwargs,
    )


def _rows(body: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(StringIO(body.decode("utf-8"))))


def test_every_goal_delivers_csv() -> None:
    """One contract for every deliverable — no goal opts out into a PDF."""
    for goal in GOALS:
        assert format_for_goal(goal) == "csv", goal
        assert content_type_for_goal(goal) == "text/csv; charset=utf-8", goal
        assert output_filename(goal, "prj-1").endswith(".csv"), goal
    assert PDF_GOALS == frozenset()


def test_artifact_is_the_252_column_delivery_format() -> None:
    """The header is the client's contract, and it does not vary by goal."""
    for goal in GOALS:
        body, filename, content_type = render_artifact(_context(goal))
        assert filename == f"{goal}_prj-1.csv"
        assert content_type == "text/csv; charset=utf-8"

        header = next(csv.reader(StringIO(body.decode("utf-8"))))
        assert header == list(DELIVERY_COLUMNS), goal
        assert len(header) == 252


def test_a_single_product_job_delivers_exactly_one_row() -> None:
    body, _, _ = render_artifact(
        _context(
            established=[
                RenderField("model", "MFC-GV-100", None, "verified", 0.95, ("ds.pdf p.2",)),
                RenderField(
                    "manufacturer", "Meridian Flow Control", None, "verified", 0.9, ("ds.pdf",)
                ),
            ]
        )
    )
    rows = _rows(body)
    assert len(rows) == 1
    assert rows[0]["Mfg_Part_Num"] == "MFC-GV-100"
    assert rows[0]["MANUFACTURER_NAME"] == "Meridian Flow Control"
    assert rows[0]["Classpath"] == "Industrial>Flow Control>Valves"


def test_established_values_land_in_attribute_triples() -> None:
    body, _, _ = render_artifact(
        _context(
            established=[
                RenderField("maximum_pressure", "285", "PSI", "verified", 0.9, ("ds.pdf p.12",)),
            ]
        )
    )
    row = _rows(body)[0]
    labels = {
        row[f"ATTRIBUTE_LABEL {i}"]: (
            row[f"ATTRIBUTE_VALUE {i}"],
            row[f"ATTRIBUTE_UOM {i}"],
        )
        for i in range(1, 51)
        if row[f"ATTRIBUTE_LABEL {i}"]
    }
    assert labels["Maximum Working Pressure"] == ("285", "PSI")


def test_a_withheld_field_prints_its_label_with_no_value() -> None:
    """The blank is the answer: the question was asked and nothing sourced it."""
    body, _, _ = render_artifact(
        _context(
            established=[
                RenderField("model", "MFC-GV-100", None, "verified", 0.95, ("ds.pdf",)),
            ],
            withheld=[RenderField("max_temperature", "", None, "missing", 0.0, ())],
        )
    )
    row = _rows(body)[0]
    slots = {
        row[f"ATTRIBUTE_LABEL {i}"]: row[f"ATTRIBUTE_VALUE {i}"]
        for i in range(1, 51)
        if row[f"ATTRIBUTE_LABEL {i}"]
    }
    assert slots["Maximum Temperature"] == ""


def test_a_replacement_job_prints_one_row_per_candidate() -> None:
    body, _, _ = render_artifact(
        _context(
            "replacement_recommendation",
            established=[
                RenderField("model", "MFC-GV-100", None, "verified", 0.9, ("ds.pdf",))
            ],
            catalog_products=[
                RenderCatalogProduct(
                    part_number="VB-220",
                    description="Vantage VB-220 2in Ball Valve",
                    manufacturer="Vantage",
                    brand="Vantage",
                    mfr_url="https://vantage.example/p/VB-220",
                    coverage="82%",
                ),
                RenderCatalogProduct(
                    part_number="TBV-12",
                    description="Titan TBV-12 12in Butterfly Valve",
                    manufacturer="Titan",
                    brand="Titan",
                    mfr_url="",
                    coverage="74%",
                ),
            ],
        )
    )
    rows = _rows(body)
    # The job's own product leads, the shortlist follows.
    assert len(rows) == 3
    assert [r["Mfg_Part_Num"] for r in rows] == ["MFC-GV-100", "VB-220", "TBV-12"]
    assert rows[1]["MFR URL"] == "https://vantage.example/p/VB-220"


def test_an_empty_record_still_produces_a_valid_file() -> None:
    """A job with nothing established delivers a header and an empty row.

    Shipping a truncated file would be worse than shipping an honest blank one:
    the client's importer expects 252 columns either way.
    """
    body, _, _ = render_artifact(_context(project_name="Untitled job"))
    rows = _rows(body)
    assert len(rows) == 1
    assert set(rows[0]) == set(DELIVERY_COLUMNS)
