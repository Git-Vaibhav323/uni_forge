from __future__ import annotations

import pytest

from shared.vocab import loader
from shared.vocab.fractions import (
    DECIMAL_TO_FRACTION,
    from_trade_fraction,
    normalize_fraction_text,
    to_trade_fraction,
)
from shared.vocab.manufacturers import (
    brand_from_description,
    known_domain,
    manufacturer_for_brand,
    resolve_manufacturer,
)
from shared.vocab.taxonomy import (
    CATEGORIES,
    category_for_classpath,
    classify_keywords,
    classpath_choices,
)
from shared.vocab.uom import (
    canonical_uom,
    format_measurement,
    is_approved_uom,
    normalize_measurements,
)

# --- fractions -------------------------------------------------------------


def test_fraction_table_covers_the_sixty_fourths_grid() -> None:
    assert len(DECIMAL_TO_FRACTION) == 63
    assert DECIMAL_TO_FRACTION["0.5"] == "1/2"
    assert DECIMAL_TO_FRACTION["0.015625"] == "1/64"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.5, "1/2"),
        (0.25, "1/4"),
        (50.25, "50-1/4"),  # the ground-truth dishwasher depth
        (23.875, "23-7/8"),  # ground-truth width
        (33.4375, "33-7/16"),  # ground-truth height
        (12.0, "12"),
        (0.015625, "1/64"),
        (-0.5, "-1/2"),
    ],
)
def test_to_trade_fraction(value: float, expected: str) -> None:
    assert to_trade_fraction(value) == expected


def test_to_trade_fraction_rejects_values_between_sixty_fourths() -> None:
    assert to_trade_fraction(0.51) is None
    assert to_trade_fraction("not a number") is None


def test_to_trade_fraction_absorbs_published_rounding() -> None:
    """0.313 is a printed 5/16; treating it as unconvertible would lose data."""
    assert to_trade_fraction(0.3125) == "5/16"
    assert to_trade_fraction(0.3126) == "5/16"


def test_from_trade_fraction_round_trips() -> None:
    assert from_trade_fraction("50-1/4") == 50.25
    assert from_trade_fraction("1/2") == 0.5
    assert from_trade_fraction("12") == 12.0
    assert from_trade_fraction("banana") is None


def test_normalize_fraction_text_only_touches_decimals() -> None:
    assert normalize_fraction_text("50.25 in depth") == "50-1/4 in depth"
    assert normalize_fraction_text("1/2 in belt") == "1/2 in belt"


# --- units -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("inches", "in"),
        ("IN.", "in"),
        ('"', "in"),
        ("Volts", "V"),
        ("amp", "A"),
        ("dBA", "dBA"),
        ("kwh", "kW-hr"),
        ("pieces", "pc"),
    ],
)
def test_canonical_uom(raw: str, expected: str) -> None:
    assert canonical_uom(raw) == expected


def test_canonical_uom_returns_none_for_unknown() -> None:
    assert canonical_uom("furlongs") is None
    assert canonical_uom("") is None


def test_is_approved_uom() -> None:
    assert is_approved_uom("in")
    assert not is_approved_uom("inches")


def test_format_measurement_keeps_a_space_and_trade_fraction() -> None:
    assert format_measurement(24, "inches") == "24 in"
    assert format_measurement(50.25, "in") == "50-1/4 in"
    assert format_measurement("120", "volts") == "120 V"
    assert format_measurement(47, "dBA") == "47 dBA"


def test_format_measurement_keeps_an_unknown_unit_rather_than_dropping_it() -> None:
    assert format_measurement("5", "sprockets") == "5 sprockets"


def test_format_measurement_handles_missing_pieces() -> None:
    assert format_measurement(None, "in") == ""
    assert format_measurement("24", None) == "24"


def test_normalize_measurements_fixes_glued_units() -> None:
    assert normalize_measurements("120V 15A") == "120 V 15 A"


def test_normalize_measurements_spaces_dimension_strings() -> None:
    assert normalize_measurements('14"x1/8"x1"') == "14 in x 1/8 in x 1 in"
    assert normalize_measurements('1/2"x18"') == "1/2 in x 18 in"


def test_normalize_measurements_leaves_words_alone() -> None:
    assert normalize_measurements("Series 3 Professional") == "Series 3 Professional"


# --- taxonomy --------------------------------------------------------------


@pytest.mark.parametrize(
    ("description", "expected_id"),
    [
        ("PDSH4816AF Dishwasher SS - Display Only", "dishwashers"),
        ("WDTS7024RZ Dishwasher SS - Display Only", "dishwashers"),
        ("DF7004WE Speed Queen Elect Dryer Wh", "dryers"),
        ("TV2000WN SQ Elect Washer", "washers"),
        ("ERFD19CGCS Element Fridge SS", "refrigerators"),
        ('49-94-1940 Milw 14"x1/8"x1" Masonry Cut Off Disc', "cutoff_wheels"),
        ('49-94-0501 Milw 4"x1/4"x5/8" Metal Grinding Wheel', "cutoff_wheels"),
        ("3M 775L Stikit Film P150 - Cubitron II 50 Disc/Box", "sanding_abrasives"),
        ("564922 60W Led BA11 50k 3pk", "lamps"),
        ("42275BK Kichler Ceiling Lt", "luminaires"),
        ("S11646 6\" Downlight Wh", "luminaires"),
        ("1x6-12' Brownstone Grooved - Harvest Azek PVC Decking", "decking"),
        ("4'x10' HardiePanel Smooth - Primed", "siding"),
        ("10-4 SO Cord (Linear Foot)", "wire_cable"),
        ("HOM3060L225PGC 225 Load Center", "distribution"),
        ("DPH31B 1\" #3 Phillips Drive - Bit", "driver_bits"),
        ("DCB1104 Dewalt 12V/20V Charger - 4 Amp", "batteries_chargers"),
        ("6' Wh Select T-Rail Kit Horiz - w/Sq Composite Balusters", "railing"),
        ("Dark Chocolate 38-E Mortar - Type N", "mortar"),
    ],
)
def test_classify_keywords_on_real_input_rows(description: str, expected_id: str) -> None:
    match = classify_keywords(description)
    assert match is not None, description
    assert match.category.id == expected_id


def test_classify_keywords_abstains_when_nothing_fires() -> None:
    assert classify_keywords("ZX4411 Assorted Sundries") is None
    assert classify_keywords("") is None


def test_dishwasher_is_not_mistaken_for_a_washer() -> None:
    """`washer` is a substring of `dishwasher` — the exclusion must hold."""
    match = classify_keywords("KDFM404KPS Dishwasher SS")
    assert match is not None
    assert match.category.id == "dishwashers"


def test_classpaths_are_unique_and_round_trip() -> None:
    choices = classpath_choices()
    assert len(choices) == len(set(choices))
    for category in CATEGORIES:
        assert category_for_classpath(category.classpath) is category


def test_category_for_classpath_rejects_an_invented_path() -> None:
    assert category_for_classpath("Made>Up>Path") is None


def test_dishwasher_attribute_order_matches_ground_truth() -> None:
    """Order is the category's, and the delivery file fixes it."""
    category = category_for_classpath(
        "Appliances & Consumer Electronics>Kitchen Appliances>Built-In Dishwashers"
    )
    assert category is not None
    assert category.attribute_order[:7] == (
        "Series",
        "Model",
        "Number of Wash Cycles",
        "Voltage Rating",
        "Amperage Rating",
        "Mounting Type",
        "Plug Type",
    )
    assert category.attribute_order[-4:] == (
        "Sound Level",
        "Material",
        "Color",
        "Additional Information",
    )


# --- manufacturers ---------------------------------------------------------


def test_resolve_manufacturer_strips_vendor_code_and_canonicalises() -> None:
    resolved = resolve_manufacturer("Freud Inc (2435)")
    assert resolved is not None
    assert resolved.name == "Freud America, Inc."
    assert resolved.brand == "Diablo®"


def test_resolve_manufacturer_handles_placeholders() -> None:
    assert resolve_manufacturer("-") is None
    assert resolve_manufacturer("") is None
    assert resolve_manufacturer("Nobody Ltd") is None


def test_distributors_are_flagged_and_offer_no_domain() -> None:
    """A wholesaler in Part_Manuf must not become MANUFACTURER_NAME's source."""
    resolved = resolve_manufacturer("Appliance Dealers Cooperative (APPDE)")
    assert resolved is not None
    assert resolved.is_distributor
    assert resolved.brand is None
    assert known_domain(resolved) is None


def test_brand_from_description_finds_the_planted_brand() -> None:
    assert brand_from_description("DCB1104 Dewalt 12V/20V Charger") == "DEWALT®"
    assert brand_from_description("1x6-12' Carmel - Trex Lineage") == "Trex®"
    assert brand_from_description("4'x10' HardiePanel Smooth") == "James Hardie®"
    assert brand_from_description("nothing branded here") is None


def test_brand_hint_recovers_the_real_manufacturer_behind_a_distributor() -> None:
    brand = brand_from_description("DF7004WE Speed Queen Elect Dryer Wh")
    assert brand == "Speed Queen®"
    maker = manufacturer_for_brand(brand)
    assert maker is not None
    assert maker.name == "Alliance Laundry Systems LLC"
    assert known_domain(maker) == "speedqueen.com"


# --- loader ----------------------------------------------------------------


def test_loader_degrades_when_no_workbook_is_present() -> None:
    """Reference workbooks are not shipped; nothing may raise on their absence."""
    assert loader.reference_path("does-not-exist") is None
    assert loader.read_sheet("manufacturers") == []
    assert loader.read_sheet("does-not-exist") == []
