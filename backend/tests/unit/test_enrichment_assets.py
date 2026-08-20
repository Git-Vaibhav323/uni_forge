from __future__ import annotations

import csv
from pathlib import Path

from shared.enrichment.assets import asset_names, slug

TRUTH = (
    Path(__file__).resolve().parents[3]
    / "seed_data"
    / "Unihack_ Expected Output - Delivery Format.csv"
)


def _truth_rows() -> list[dict[str, str]]:
    with TRUTH.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_the_convention_reproduces_both_ground_truth_rows() -> None:
    """The naming rule is read off the delivered file, so it must match it."""
    for truth in _truth_rows():
        names = asset_names(truth["BRAND_NAME"], truth["Mfg_Part_Num"])
        assert names["Product Image"] == truth["Product Image"]
        assert names["Specification Sheet"] == truth["Specification Sheet"]


def test_trademark_symbols_are_dropped_not_replaced() -> None:
    assert slug("FRIGIDAIRE®") == "FRIGIDAIRE"
    assert slug("Whirlpool®") == "Whirlpool"
    assert slug("3M®") == "3M"


def test_a_part_number_keeps_its_own_punctuation() -> None:
    """`3MABR-7100075678` names a file; `3MABR_7100075678` names nothing."""
    names = asset_names("3M®", "3MABR-7100075678")
    assert names["Product Image"] == "3M_3MABR-7100075678.jpg"
    assert asset_names("Milwaukee®", "49-94-1940")["Product Image"] == (
        "Milwaukee_49-94-1940.jpg"
    )


def test_punctuation_in_a_manufacturer_name_becomes_one_separator() -> None:
    assert slug("Freud America, Inc.") == "Freud_America_Inc"


def test_no_brand_or_no_part_number_names_nothing() -> None:
    """A name built from a blank half would collide across every unbranded row."""
    assert asset_names(None, "PDSH4816AF") == {}
    assert asset_names("FRIGIDAIRE®", None) == {}
    assert asset_names("", "") == {}
