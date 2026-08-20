from __future__ import annotations

import pytest

from shared.enrichment.tokens import (
    expand_abbreviations,
    leading_part_number,
    qualifier_clause,
    with_clause,
    scan,
)


def _value(description: str, label: str) -> str | None:
    fact = scan(description).by_label(label)
    return fact.value if fact else None


def _uom(description: str, label: str) -> str | None:
    fact = scan(description).by_label(label)
    return fact.uom if fact else None


# --- part numbers ----------------------------------------------------------


def test_leading_part_number_is_recovered() -> None:
    assert leading_part_number("DCB518ASTS06G Diablo 1/2\"x18\" - Sanding Belt") == "DCB518ASTS06G"
    assert leading_part_number("49-94-1940 Milw 14\" Cut Off Disc") == "49-94-1940"
    assert leading_part_number("564922 60W Led BA11 50k 3pk") == "564922"


def test_a_dimension_is_not_a_part_number() -> None:
    """`1x6-12'` opens a decking row and would poison MANUFACTURER_PART_NUMBER."""
    assert leading_part_number("1x6-12' Brownstone Grooved - Harvest Azek PVC Decking") is None
    assert leading_part_number("4'x10' HardiePanel Smooth - Primed") is None


def test_qualifier_clause_is_split_off() -> None:
    assert qualifier_clause("PDSH4816AF Dishwasher SS - Display Only") == "Display Only"
    assert qualifier_clause("KDFM404KPS Dishwasher SS") is None


# --- abbreviations ---------------------------------------------------------


def test_expand_abbreviations_spells_trade_shorthand_out() -> None:
    assert expand_abbreviations("42275BK Kichler Ceiling Lt") == "42275BK Kichler Ceiling Light"
    assert expand_abbreviations("DC5004WE Elect Dryer Wh") == "DC5004WE Electric Dryer White"


def test_ambiguous_shorthand_is_left_alone() -> None:
    """`SQ` is Speed Queen on appliances and Square on decking — don't guess."""
    assert expand_abbreviations("TV2000WN SQ Elect Washer") == "TV2000WN SQ Electric Washer"
    assert "Square" not in expand_abbreviations("7/8nx6-20' Millstone Sq Edge")


def test_expand_abbreviations_leaves_model_numbers_alone() -> None:
    """`SS` means stainless steel as a word, but not inside `PDSH4816AF`."""
    assert "Stainless Steel" not in expand_abbreviations("PDSH4816AF")
    assert expand_abbreviations("PDSH4816AF Dishwasher SS") == (
        "PDSH4816AF Dishwasher Stainless Steel"
    )


# --- dimensions ------------------------------------------------------------


def test_three_part_dimension_is_captured_whole() -> None:
    assert _value('49-94-1940 Milw 14"x1/8"x1" Masonry Cut Off Disc', "Size") == (
        '14" x 1/8" x 1"'
    )


def test_two_part_dimension_is_captured_whole() -> None:
    assert _value('DCB518ASTS06G Diablo 1/2"x18" - Sanding Belt 6pc', "Size") == '1/2" x 18"'


def test_nominal_lumber_size_is_its_own_label() -> None:
    scanned = scan("1x6-12' Brownstone Grooved - Harvest Azek PVC Decking")
    assert scanned.by_label("Nominal Size") is not None
    assert scanned.by_label("Nominal Size").value == "1 x 6-12'"


# --- electrical ------------------------------------------------------------


def test_voltage_and_amperage() -> None:
    assert _value("JT1-549 JWBS18SFX 18\" Bandsaw - 1.75HP 1PH 115V", "Voltage Rating") == "115"
    assert _uom("JT1-549 JWBS18SFX 18\" Bandsaw - 1.75HP 1PH 115V", "Voltage Rating") == "V"
    assert _value("DCB1104 Dewalt 12V/20V Charger - 4 Amp", "Amperage Rating") == "4"


def test_horsepower_and_phase() -> None:
    description = 'JT1-549 JWBS18SFX 18" Bandsaw - 1.75HP 1PH 115V'
    assert _value(description, "Horsepower") == "1.75"
    assert _value(description, "Phase") == "1"


def test_wattage() -> None:
    assert _value("564922 60W Led BA11 50k 3pk", "Wattage") == "60"
    assert _uom("564922 60W Led BA11 50k 3pk", "Wattage") == "W"


# --- lighting --------------------------------------------------------------


def test_short_kelvin_is_expanded_to_a_real_colour_temperature() -> None:
    """`50k` on a lamp is 5000 K — printing 50 K would be nonsense."""
    assert _value("564922 60W Led BA11 50k 3pk", "Color Temperature") == "5000"
    assert _uom("564922 60W Led BA11 50k 3pk", "Color Temperature") == "K"
    assert _value("573378 60W Led Med 27k 3pk", "Color Temperature") == "2700"


def test_bulb_shape() -> None:
    assert _value("564922 60W Led BA11 50k 3pk", "Bulb Shape") == "BA11"
    assert _value("568444 90W Led Par38 50k 2pk", "Bulb Shape") == "Par38"


# --- abrasives -------------------------------------------------------------


def test_grit_in_both_notations() -> None:
    assert _value("3M 775L Stikit Film P150 - Cubitron II 50 Disc/Box", "Grit") == "150"
    assert _value("Sanding Belt 80 Grit", "Grit") == "80"


# --- packaging -------------------------------------------------------------


@pytest.mark.parametrize(
    ("description", "quantity", "uom"),
    [
        ("564922 60W Led BA11 50k 3pk", "3", "PK"),
        ('DCB518ASTS06G Diablo 1/2"x18" - Sanding Belt 6pc', "6", "pc"),
        ("3M 775L Stikit Film P150 - Cubitron II 50 Disc/Box", "50", "BX"),
    ],
)
def test_quantity_per_package(description: str, quantity: str, uom: str) -> None:
    assert _value(description, "Quantity per Package") == quantity
    assert _uom(description, "Quantity per Package") == uom


# --- colour and material ---------------------------------------------------


def test_colour_from_trade_shorthand() -> None:
    assert _value("DC5004WE SQ Elect Dryer Wh", "Color") == "White"
    assert _value("62-1787 15\" Ceiling Lt Bk", "Color") == "Black"


def test_stainless_steel_shorthand() -> None:
    assert _value("KDFM404KPS Dishwasher SS", "Color") == "Stainless Steel"


def test_no_fact_is_invented_from_an_empty_description() -> None:
    scanned = scan("")
    assert scanned.facts == []
    assert scanned.part_number is None


def test_unrecognised_description_yields_no_facts_rather_than_guesses() -> None:
    scanned = scan("9516 Kneeling Pad& Bttl Opener")
    assert scanned.labels() == set()


# --- residual --------------------------------------------------------------


def test_residual_keeps_the_product_noun_phrase() -> None:
    scanned = scan('49-94-1940 Milw 14"x1/8"x1" Masonry Cut Off Disc')
    assert "Cut Off Disc" in scanned.residual
    assert "49-94-1940" not in scanned.residual
    assert '14"' not in scanned.residual


def test_facts_carry_the_text_they_came_from() -> None:
    """Every value must be traceable back to a quote — that is the whole rule."""
    scanned = scan("564922 60W Led BA11 50k 3pk")
    assert scanned.facts
    for fact in scanned.facts:
        assert fact.quote
        assert fact.quote in "564922 60W Led BA11 50k 3pk"


# --- what a part ships with ------------------------------------------------


def test_with_clause_is_recovered_and_expanded() -> None:
    assert (
        with_clause("6' Wh Select T-Rail Kit Horiz - w/Sq Composite Balusters")
        == "With Sq Composite Balusters"
    )
    assert with_clause("3202-20 Milw Voltage Detector w/ LED") == "With LED"


def test_several_with_clauses_collapse_into_one_line() -> None:
    """`With A, B` is how the ground-truth rows print more than one inclusion."""
    assert (
        with_clause("3030 Slider 3900 United Black WH Int LowE-2 w/Half Scrn w/J")
        == "With Half Scrn, J"
    )


def test_a_row_naming_no_inclusion_gets_no_with_clause() -> None:
    assert with_clause("PDSH4816AF Dishwasher SS - Display Only") is None
    assert with_clause("") is None


# --- profiles, fuel and counts ---------------------------------------------


def test_edge_profile_is_normalised_to_one_spelling() -> None:
    assert _value("1x6-16' Coastline Sq Edge - Vintage Azek PVC Decking", "Edge Profile") == (
        "Square Edge"
    )
    assert _value("1x6-12' Coastline Grooved - Vintage Azek", "Edge Profile") == "Grooved"
    assert _value('3/8" 4x10 Smart Pan Cedar - No-Groove', "Edge Profile") == "Ungrooved"


def test_fuel_type_needs_the_appliance_noun_beside_it() -> None:
    """A bare `Elect` is electrical tape as often as it is an electric dryer."""
    assert _value("DC5004BG SQ Gas Dryer Bk", "Fuel Type") == "Gas"
    assert _value("DV2000WE SQ Elect Washer", "Fuel Type") == "Electric"
    assert _value("3/4x60' Vinyl Elect Tape", "Fuel Type") is None


def test_a_bare_decimal_gauge_keeps_its_leading_point() -> None:
    """`.131` is a nail shank; `131` is a wrong number that looks plausible."""
    assert _value('K527APBXR Senco .131x3" SM BB - 500CT', "Size") == '.131 x 3"'


def test_a_count_suffix_is_a_package_quantity() -> None:
    assert _value('K527APBXR Senco .131x3" SM BB - 500CT', "Quantity per Package") == "500"


# --- positional colour -----------------------------------------------------


def test_colour_between_the_size_and_the_edge_profile_is_recovered() -> None:
    assert _value("1x6-16' Coastline Sq Edge - Vintage Azek PVC Decking", "Color") == "Coastline"
    assert _value("1x6-16' English Walnut Sq Edge - Vintage Azek", "Color") == "English Walnut"
    assert _value("1nx6-16' Biscayne Sq Edge - Trex Transcend Lineage", "Color") == "Biscayne"


def test_the_colour_rule_does_not_reach_across_a_clause_break() -> None:
    """`Smart Pan Cedar` sits before the ` - `; it is the product, not a colour."""
    assert _value('3/8" 16"x16\' Smart Pan Cedar - No-Groove Sq Edge B&B', "Color") is None


def test_a_named_colour_word_beats_the_positional_guess() -> None:
    assert _value("1x6-16' Black Sq Edge - Azek", "Color") == "Black"
