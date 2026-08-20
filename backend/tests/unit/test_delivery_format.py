from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path

import pytest

from shared.delivery_format import (
    DELIVERY_COLUMNS,
    MAX_ATTRIBUTES,
    MAX_FEATURES,
    DeliveryRow,
    UnknownColumnError,
    csv_cell,
    render_delivery_csv,
    render_delivery_csv_bytes,
)

TRUTH = (
    Path(__file__).resolve().parents[3]
    / "seed_data"
    / "Unihack_ Expected Output - Delivery Format.csv"
)


def _truth_header() -> list[str]:
    with TRUTH.open(encoding="utf-8-sig", newline="") as handle:
        return next(csv.reader(handle))


def test_columns_match_ground_truth_header_exactly() -> None:
    """The delivery header is a contract with the client — order included."""
    assert list(DELIVERY_COLUMNS) == _truth_header()
    assert len(DELIVERY_COLUMNS) == 252


def test_column_names_are_unique() -> None:
    assert len(set(DELIVERY_COLUMNS)) == len(DELIVERY_COLUMNS)


def test_rendered_header_matches_ground_truth() -> None:
    rendered = render_delivery_csv([])
    header = next(csv.reader(StringIO(rendered)))
    assert header == _truth_header()


def test_set_records_value_and_provenance() -> None:
    row = DeliveryRow()
    row.set("PART_NUMBER", "20887830", source="input.PART_NUMBER", confidence=1.0)

    assert row.get("PART_NUMBER") == "20887830"
    assert row.provenance()["PART_NUMBER"]["source"] == "input.PART_NUMBER"


def test_blank_value_leaves_the_column_unset() -> None:
    """An empty extraction is an abstention, not a cell."""
    row = DeliveryRow()
    row.set("UNSPSC", "", source="rules")
    row.set("UPC", None, source="rules")

    assert row.filled_count() == 0
    assert "UNSPSC" not in row.provenance()


def test_invoice_desc_is_forced_uppercase() -> None:
    row = DeliveryRow()
    row.set("INVOICE_DESC", "Dishwasher leg 5 sst", source="rules")
    assert row.get("INVOICE_DESC") == "DISHWASHER LEG 5 SST"


def test_withhold_records_a_reason_and_never_prints() -> None:
    row = DeliveryRow()
    row.withhold("UNSPSC", "no UNSPSC master data available")

    assert row.withheld["UNSPSC"] == "no UNSPSC master data available"
    assert row.get("UNSPSC") == ""


def test_setting_a_withheld_column_clears_the_reason() -> None:
    row = DeliveryRow()
    row.withhold("Warranty", "not stated by the manufacturer")
    row.withhold("Warranty", "not stated by the manufacturer")
    row.set("Warranty", "1 Year", source="mfr-page")

    assert "Warranty" not in row.withheld
    assert row.get("Warranty") == "1 Year"


def test_withhold_does_not_overwrite_an_existing_value() -> None:
    row = DeliveryRow()
    row.set("Warranty", "1 Year", source="mfr-page")
    row.withhold("Warranty", "unknown")

    assert row.get("Warranty") == "1 Year"
    assert "Warranty" not in row.withheld


def test_unknown_column_is_rejected() -> None:
    row = DeliveryRow()
    with pytest.raises(UnknownColumnError):
        row.set("NOT_A_COLUMN", "x", source="rules")
    with pytest.raises(UnknownColumnError):
        row.withhold("NOT_A_COLUMN", "why")


def test_attributes_fill_sequential_triples() -> None:
    row = DeliveryRow()
    row.set_attribute("Series", "Professional Series", None, source="desc")
    row.set_attribute("Voltage Rating", "120", "V", source="desc")

    assert row.get("ATTRIBUTE_LABEL 1") == "Series"
    assert row.get("ATTRIBUTE_VALUE 1") == "Professional Series"
    assert row.get("ATTRIBUTE_UOM 1") == ""
    assert row.get("ATTRIBUTE_LABEL 2") == "Voltage Rating"
    assert row.get("ATTRIBUTE_VALUE 2") == "120"
    assert row.get("ATTRIBUTE_UOM 2") == "V"


def test_a_label_with_no_value_still_claims_its_slot() -> None:
    """Attribute order belongs to the category, so gaps keep their position."""
    row = DeliveryRow()
    row.set_attribute("Series", "Eco Series", None, source="desc")
    row.set_attribute("Model", None, None, source="desc")
    row.set_attribute("Number of Wash Cycles", "5", None, source="desc")

    assert row.get("ATTRIBUTE_LABEL 2") == "Model"
    assert row.get("ATTRIBUTE_VALUE 2") == ""
    assert row.get("ATTRIBUTE_LABEL 3") == "Number of Wash Cycles"


def test_attributes_stop_at_fifty() -> None:
    row = DeliveryRow()
    for i in range(MAX_ATTRIBUTES):
        assert row.set_attribute(f"Attr {i}", "v", source="desc") == i + 1
    assert row.set_attribute("Overflow", "v", source="desc") is None


def test_features_fill_sequentially_and_cap_at_twenty() -> None:
    row = DeliveryRow()
    written = row.set_features([f"feature {i}" for i in range(25)], source="llm")

    assert written == MAX_FEATURES
    assert row.get("ITEM_FEATURES_1") == "feature 0"
    assert row.get("ITEM_FEATURES_20") == "feature 19"


def test_to_row_covers_every_column() -> None:
    row = DeliveryRow()
    row.set("PART_NUMBER", "1", source="input")
    flat = row.to_row()

    assert set(flat) == set(DELIVERY_COLUMNS)
    assert flat["PART_NUMBER"] == "1"
    assert flat["UNSPSC"] == ""


def test_coverage_reflects_filled_columns() -> None:
    row = DeliveryRow()
    assert row.coverage() == 0.0
    row.set("PART_NUMBER", "1", source="input")
    assert row.coverage() == pytest.approx(1 / len(DELIVERY_COLUMNS))


def test_csv_cell_neutralises_formula_injection() -> None:
    assert csv_cell("=cmd|'/c calc'!A1") == "'=cmd|'/c calc'!A1"
    assert csv_cell("@SUM(A1)") == "'@SUM(A1)"
    # Signed payloads still get escaped — the formula syntax gives them away.
    assert csv_cell("-2+3+cmd|'/c calc'!A0") == "'-2+3+cmd|'/c calc'!A0"
    assert csv_cell("+SUM(A1)") == "'+SUM(A1)"
    assert csv_cell(None) == ""


def test_csv_cell_leaves_signed_catalogue_text_alone() -> None:
    """The guard must not rewrite the data it is guarding.

    `-- Unbranded --` fills three columns on nearly every row and `-1/2 in` is
    an ordinary dimension; the ground-truth delivery file writes both bare.
    Escaping them would corrupt every row to stop an attack that isn't there.
    """
    assert csv_cell("-- Unbranded --") == "-- Unbranded --"
    assert csv_cell("-- No Unilog Brand --") == "-- No Unilog Brand --"
    assert csv_cell("-1/2 in") == "-1/2 in"
    assert csv_cell("1/2 in") == "1/2 in"


def test_written_file_has_no_blank_rows_in_text_mode(tmp_path: Path) -> None:
    """`Path.write_text` must not double the line endings.

    A CRLF terminator inside the returned string gets translated again on
    Windows, yielding `\\r\\r\\n` and a blank row between every record — a
    corrupt file that still looks plausible until someone opens it.
    """
    rows = [DeliveryRow() for _ in range(3)]
    for index, row in enumerate(rows):
        row.set("Mfg_Part_Num", f"PART-{index}", source="input")

    target = tmp_path / "delivery.csv"
    target.write_text(render_delivery_csv(rows), encoding="utf-8")

    with target.open(encoding="utf-8", newline="") as handle:
        parsed = list(csv.reader(handle))

    assert len(parsed) == 4  # header + 3 rows, no blanks
    assert all(len(row) == 252 for row in parsed)


def test_bytes_helper_writes_a_clean_file(tmp_path: Path) -> None:
    rows = [DeliveryRow()]
    rows[0].set("Mfg_Part_Num", "PART-1", source="input")

    target = tmp_path / "delivery.csv"
    target.write_bytes(render_delivery_csv_bytes(rows))

    with target.open(encoding="utf-8", newline="") as handle:
        parsed = list(csv.reader(handle))

    assert len(parsed) == 2
    assert parsed[1][DELIVERY_COLUMNS.index("Mfg_Part_Num")] == "PART-1"


def test_render_round_trips_values_unchanged() -> None:
    row = DeliveryRow()
    row.set("Mfg_Part_Num", "WDTS7024RZ", source="input")
    row.set(
        "LONG_DESC1",
        'Whirlpool® Dishwasher, 120 V, 23-7/8 in W, "quiet" model',
        source="rules",
    )
    row.set_attribute("Sound Level", "41", "dBA", source="desc")

    parsed = list(csv.DictReader(StringIO(render_delivery_csv([row]))))

    assert len(parsed) == 1
    assert parsed[0]["Mfg_Part_Num"] == "WDTS7024RZ"
    assert parsed[0]["LONG_DESC1"] == 'Whirlpool® Dishwasher, 120 V, 23-7/8 in W, "quiet" model'
    assert parsed[0]["ATTRIBUTE_UOM 1"] == "dBA"
    assert parsed[0]["UNSPSC"] == ""
