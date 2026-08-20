from __future__ import annotations

import csv
from pathlib import Path

import pytest

from shared.catalog_parser import CatalogPart, normalize_catalog_row
from shared.delivery_format import DELIVERY_COLUMNS
from shared.enrichment import enrich_part
from shared.enrichment.attributes import build_slots
from shared.enrichment.brands import resolve
from shared.enrichment.classify import classify
from shared.enrichment.descriptions import DescriptionInput, build
from shared.enrichment.pipeline import NEEDS_REVIEW, UNCLASSIFIED
from shared.enrichment.tokens import Fact, scan
from shared.llm_ranker import LlmSettings
from shared.vocab.taxonomy import category_for_classpath

TRUTH = (
    Path(__file__).resolve().parents[3]
    / "seed_data"
    / "Unihack_ Expected Output - Delivery Format.csv"
)

DISHWASHER = category_for_classpath(
    "Appliances & Consumer Electronics>Kitchen Appliances>Built-In Dishwashers"
)


def _part(
    mpn: str = "PDSH4816AF",
    desc: str = "PDSH4816AF Dishwasher SS - Display Only",
    e1: str = "-- Unbranded --",
    unilog: str = "-- No Unilog Brand --",
    dib: str = "-- No DIB Brand --",
    manuf: str = "Appliance Dealers Cooperative (APPDE)",
) -> CatalogPart:
    row = {
        "Mfg_Part_Num": mpn,
        "Part_Desc": desc,
        "E1_Brand": e1,
        "Unilog_Brand": unilog,
        "DIB_Brand": dib,
        "Part_Manuf": manuf,
    }
    part = normalize_catalog_row(2, row)
    assert part is not None
    return part


def _truth_rows() -> list[dict[str, str]]:
    with TRUTH.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


# --- classification --------------------------------------------------------


def test_classify_uses_rules_without_an_llm() -> None:
    result = classify("PDSH4816AF Dishwasher SS - Display Only")
    assert result is not None
    assert result.source == "rules"
    assert result.category.fine == "Dishwashers"


def test_classify_abstains_rather_than_guessing() -> None:
    assert classify("ZX4411 Assorted Sundries") is None


def test_classify_does_not_call_a_disabled_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    called = False

    def _boom(*args: object, **kwargs: object) -> str:
        nonlocal called
        called = True
        return ""

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _boom)
    assert classify("ZX4411 Assorted Sundries", llm=LlmSettings(provider="off", api_key=None)) is None
    assert not called


def test_llm_answer_off_the_approved_list_is_discarded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A model that invents a classpath must not get it into the output."""
    monkeypatch.setattr(
        "shared.enrichment.classify._call_llm",
        lambda prompt, llm: '{"classpath": "Made Up>Category>Path"}',
    )
    result = classify("ZX4411 Assorted Sundries", llm=LlmSettings(provider="gemini", api_key="k"))
    assert result is None


def test_llm_answer_on_the_approved_list_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "shared.enrichment.classify._call_llm",
        lambda prompt, llm: (
            '```json\n{"classpath": '
            '"Appliances & Consumer Electronics>Kitchen Appliances>Built-In Dishwashers"}\n```'
        ),
    )
    result = classify("ZX4411 Assorted Sundries", llm=LlmSettings(provider="gemini", api_key="k"))
    assert result is not None
    assert result.source == "llm"
    assert result.category.fine == "Dishwashers"


def test_llm_failure_falls_back_to_abstention(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(prompt: str, llm: LlmSettings) -> str:
        raise RuntimeError("network down")

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _raise)
    assert classify("ZX4411 Assorted Sundries", llm=LlmSettings(provider="gemini", api_key="k")) is None


# --- brands ----------------------------------------------------------------


def test_distributor_in_part_manuf_never_becomes_the_manufacturer() -> None:
    """`Appliance Dealers Cooperative` is a co-op, not a maker."""
    resolution = resolve(_part(desc="KDFM404KPS Dishwasher SS", mpn="KDFM404KPS"))
    assert resolution.manufacturer_name != "Appliance Dealers Cooperative, Inc."
    assert resolution.corrected_distributor == "Appliance Dealers Cooperative, Inc."


def test_description_hint_recovers_the_maker_behind_a_distributor() -> None:
    resolution = resolve(_part(desc="DF7004WE Speed Queen Elect Dryer Wh", mpn="DF7004WE"))
    assert resolution.manufacturer_name == "Alliance Laundry Systems LLC"
    assert resolution.brand_name == "Speed Queen®"


def test_appliance_mpn_prefix_is_only_trusted_inside_appliances() -> None:
    part = _part(mpn="WDTS7024RZ", desc="WDTS7024RZ Dishwasher SS - Display Only")
    assert resolve(part, is_appliance=True).brand_name == "Whirlpool®"
    # Same code, non-appliance row: prefixes collide across categories, so the
    # hint must not fire.
    assert resolve(part, is_appliance=False).brand_name is None


def test_agreed_brand_column_wins_and_is_canonicalised() -> None:
    resolution = resolve(_part(e1="TREX", desc="1x6-12' Carmel - Trex Lineage", manuf="Parksite (6151)"))
    assert resolution.brand_name == "Trex®"
    assert resolution.brand_source == "brand-column"


def test_disagreeing_brand_columns_are_not_averaged() -> None:
    resolution = resolve(_part(e1="TREX", dib="DEWALT", desc="something", manuf="-"))
    assert resolution.evaluation is not None
    assert resolution.evaluation.status == "conflict"


# --- attributes ------------------------------------------------------------


def test_slots_follow_the_category_order_not_the_fact_order() -> None:
    facts = [
        Fact(label="Color", value="Stainless Steel"),
        Fact(label="Voltage Rating", value="120", uom="V"),
    ]
    slots = build_slots(facts, DISHWASHER)
    labels = [slot.label for slot in slots]

    assert labels.index("Voltage Rating") < labels.index("Color")
    assert labels[0] == "Series"


def test_gaps_inside_the_order_are_preserved() -> None:
    """The ground-truth rows keep empty labels in sequence — so do we."""
    slots = build_slots([Fact(label="Sound Level", value="47", uom="dBA")], DISHWASHER)
    labels = [slot.label for slot in slots]

    assert labels[:3] == ["Series", "Model", "Number of Wash Cycles"]
    assert not slots[0].filled
    assert slots[labels.index("Sound Level")].filled


def test_trailing_empty_labels_are_dropped() -> None:
    slots = build_slots([Fact(label="Series", value="Eco Series")], DISHWASHER)
    assert slots[-1].label == "Series"
    assert len(slots) == 1


def test_facts_outside_the_category_order_are_still_delivered() -> None:
    slots = build_slots(
        [Fact(label="Series", value="Pro"), Fact(label="Grit", value="150")], DISHWASHER
    )
    assert any(slot.label == "Grit" and slot.filled for slot in slots)


def test_no_category_still_produces_slots_from_facts() -> None:
    slots = build_slots([Fact(label="Grit", value="150")], None)
    assert [slot.label for slot in slots] == ["Grit"]


# --- descriptions ----------------------------------------------------------


def test_no_item_type_builds_nothing() -> None:
    """Without a product noun there is no sentence — abstain, don't assemble."""
    built = build(DescriptionInput(item_type="", brand="Whirlpool®", mpn="WDTS7024RZ"))
    assert built.short == ""
    assert built.long == ""
    assert built.product_name == ""


def test_invoice_desc_is_uppercase_and_within_forty_characters() -> None:
    slots = build_slots(
        [
            Fact(label="Voltage Rating", value="120", uom="V"),
            Fact(label="Amperage Rating", value="15", uom="A"),
            Fact(label="Material", value="Stainless Steel"),
        ],
        DISHWASHER,
    )
    built = build(
        DescriptionInput(item_type="Dishwasher", brand="FRIGIDAIRE®", slots=tuple(slots))
    )

    assert built.invoice == built.invoice.upper()
    assert len(built.invoice) <= 40
    assert built.invoice.startswith("DISHWASHER")


def test_invoice_desc_compresses_rather_than_overflowing() -> None:
    slots = build_slots([Fact(label="Material", value="Stainless Steel")], DISHWASHER)
    built = build(DescriptionInput(item_type="Dishwasher", slots=tuple(slots)))
    assert "SST" in built.invoice


def test_retail_desc_carries_no_brand() -> None:
    built = build(
        DescriptionInput(item_type="Dishwasher", brand="FRIGIDAIRE®", series="Eco Series")
    )
    assert "FRIGIDAIRE" not in built.retail
    assert built.retail.startswith("Eco Series Dishwasher")


def test_short_desc_leads_with_brand_series_mpn() -> None:
    built = build(
        DescriptionInput(
            item_type="Dishwasher",
            brand="Whirlpool®",
            series="Eco Series",
            mpn="WDTS7024RZ",
        )
    )
    assert built.short.startswith("Whirlpool® Eco Series WDTS7024RZ Dishwasher")


def test_a_short_mobile_desc_is_reported_not_padded_with_filler() -> None:
    built = build(DescriptionInput(item_type="Dryer"))
    assert "MOBILE_DESC" in built.violations
    assert "minimum" in built.violations["MOBILE_DESC"]


def test_long_desc_over_the_limit_is_trimmed_on_a_word_boundary() -> None:
    slots = tuple(
        build_slots([Fact(label="Material", value="Stainless Steel " * 200)], DISHWASHER)
    )
    built = build(DescriptionInput(item_type="Dishwasher", slots=slots))
    assert len(built.long) <= 1000
    assert not built.long.endswith(" ")
    assert "LONG_DESC1" in built.violations


# --- pipeline --------------------------------------------------------------


def test_enrich_part_produces_the_full_column_set() -> None:
    enriched = enrich_part(_part())
    row = enriched.row.to_row()
    assert set(row) == set(DELIVERY_COLUMNS)


def test_feed_columns_are_reproduced_verbatim() -> None:
    part = _part()
    row = enrich_part(part).row
    assert row.get("Mfg_Part_Num") == part.mfg_part_num
    assert row.get("Part_Desc") == part.part_desc
    assert row.get("Part_Manuf") == part.part_manuf


def test_unsourceable_columns_are_withheld_with_a_reason() -> None:
    enriched = enrich_part(_part())
    for column in ("UNSPSC", "UPC", "List Price", "Country Of Origin"):
        assert enriched.row.get(column) == ""
        assert enriched.row.withheld[column]


def test_mfr_url_is_withheld_rather_than_guessed_from_the_domain() -> None:
    """A plausible URL that 404s is worse than an empty cell."""
    enriched = enrich_part(_part(desc="DF7004WE Speed Queen Elect Dryer Wh", mpn="DF7004WE"))
    assert enriched.row.get("MFR URL") == ""
    assert "speedqueen.com" in enriched.row.withheld["MFR URL"]


def test_unclassified_row_withholds_classification_and_descriptions() -> None:
    enriched = enrich_part(_part(desc="ZX4411 Assorted Sundries", mpn="ZX4411", manuf="-"))
    assert enriched.status == UNCLASSIFIED
    for column in ("Dept", "Class", "Fine", "Classpath", "SHORT_DESC", "LONG_DESC1"):
        assert enriched.row.get(column) == ""
        assert column in enriched.row.withheld


def test_distributor_without_a_hint_is_flagged_for_review() -> None:
    enriched = enrich_part(_part(desc="KDFM404KPS Dishwasher SS", mpn="ZZZZ999"))
    assert enriched.status == NEEDS_REVIEW
    assert any("distributor" in note for note in enriched.notes)


def test_every_populated_column_carries_provenance() -> None:
    """The evidence-first rule, checked per cell."""
    enriched = enrich_part(_part())
    provenance = enriched.row.provenance()
    for column in enriched.row.cells:
        assert provenance[column]["source"]


def test_ground_truth_rows_reproduce_classification_and_attribute_order() -> None:
    """The two known-good rows: category, labels and brand must come out right."""
    for index, truth in enumerate(_truth_rows(), start=2):
        part = normalize_catalog_row(index, dict(truth))
        assert part is not None
        row = enrich_part(part, sku=truth["SKU - MY_PART_NUMBER"]).row

        assert row.get("Dept") == truth["Dept"]
        assert row.get("Class") == truth["Class"]
        assert row.get("Fine") == truth["Fine"]
        assert row.get("Classpath") == truth["Classpath"]
        assert row.get("BRAND_NAME") == truth["BRAND_NAME"]
        assert row.get("SKU - MY_PART_NUMBER") == truth["SKU - MY_PART_NUMBER"]
        for slot in range(1, 15):
            column = f"ATTRIBUTE_LABEL {slot}"
            assert row.get(column) == truth[column], column


def test_pipeline_never_invents_an_attribute_value() -> None:
    """Every printed attribute value must trace to a quote in the description."""
    part = _part(desc="564922 60W Led BA11 50k 3pk", mpn="564922", manuf="Phillips Lighting (5831)")
    enriched = enrich_part(part)
    scanned = scan(part.part_desc)
    recovered = {fact.value for fact in scanned.facts}

    for slot in range(1, 51):
        value = enriched.row.get(f"ATTRIBUTE_VALUE {slot}")
        if value:
            assert value in recovered, value


# --- description rules read off the ground truth ---------------------------


def test_mobile_desc_drops_the_trademark_symbols_the_others_keep() -> None:
    """Truth reads `Whirlpool, Dishwasher, …` on mobile and `Whirlpool®` on short."""
    source = DescriptionInput(
        item_type="Dishwasher",
        manufacturer="Whirlpool Corporation",
        brand="Whirlpool®",
        series="Eco Series",
        mpn="WDTS7024RZ",
    )
    built = build(source)

    assert "®" not in built.mobile
    assert "®" in built.short
    assert "®" in built.long


def test_mobile_desc_reproduces_the_ground_truth_whirlpool_line() -> None:
    """`Whirlpool Corporation Whirlpool` stutters, so the manufacturer goes.

    The delivered row leads with `Whirlpool` alone even though the longer lead
    would have fitted inside 80 characters — the brand is already inside the
    manufacturer's name. What the prefix gives up, a recovered attribute takes.
    """
    built = build(
        DescriptionInput(
            item_type="Dishwasher",
            manufacturer="Whirlpool Corporation",
            brand="Whirlpool®",
            series="Eco Series",
            mpn="WDTS7024RZ",
            slots=tuple(build_slots([Fact(label="Mounting Type", value="Built-in")], DISHWASHER)),
        )
    )

    assert built.mobile == "Whirlpool, Dishwasher, Eco Series, WDTS7024RZ, Built-in Mounting"
    assert 60 <= len(built.mobile) <= 80


def test_mobile_desc_reproduces_the_ground_truth_frigidaire_line() -> None:
    """No stutter here, so the manufacturer stays — the other truth setting."""
    built = build(
        DescriptionInput(
            item_type="Dishwasher",
            manufacturer="Rheem Manufacturing",
            brand="FRIGIDAIRE®",
            series="Professional Series",
            mpn="PDSH4816AF",
        )
    )
    assert built.mobile == (
        "Rheem Manufacturing FRIGIDAIRE, Dishwasher, Professional Series, PDSH4816AF"
    )
    assert 60 <= len(built.mobile) <= 80


def test_mobile_desc_pads_from_recovered_attributes_not_from_filler() -> None:
    """Every phrase added to reach the floor has to be a value we recovered."""
    slots = tuple(
        build_slots(
            [
                Fact(label="Voltage Rating", value="120", uom="V"),
                Fact(label="Material", value="Stainless Steel"),
            ],
            DISHWASHER,
        )
    )
    built = build(
        DescriptionInput(item_type="Dishwasher", brand="GE®", mpn="PDT715SYVFS", slots=slots)
    )

    assert built.mobile == "GE, Dishwasher, PDT715SYVFS, 120 V, Stainless Steel"
    # Still short of 60 — and reported as such rather than padded out.
    assert "minimum" in built.violations["MOBILE_DESC"]


def test_black_stainless_steel_compresses_to_one_token_not_two() -> None:
    """`STAINLESS STEEL` must not claim its tail first — that costs three of forty."""
    slots = build_slots([Fact(label="Color", value="Black Stainless Steel")], DISHWASHER)
    built = build(DescriptionInput(item_type="Dishwasher", slots=tuple(slots)))
    assert "BSST" in built.invoice
    assert "BK SST" not in built.invoice


# --- what a part ships with ------------------------------------------------


def test_the_with_column_carries_the_feed_s_w_slash_clause() -> None:
    enriched = enrich_part(
        _part(
            mpn="RK6WH",
            desc="6' Wh Select T-Rail Kit Horiz - w/Sq Composite Balusters",
            manuf="Fortress Railing Products (FORTR)",
        )
    )
    assert enriched.row.get("With") == "With Sq Composite Balusters"


def test_a_row_naming_no_inclusion_withholds_the_with_column() -> None:
    enriched = enrich_part(_part())
    assert enriched.row.get("With") == ""
    assert enriched.row.withheld["With"]


# --- asset naming ----------------------------------------------------------


def test_asset_columns_follow_the_delivery_naming_convention() -> None:
    enriched = enrich_part(_part(mpn="WDTS7024RZ", desc="WDTS7024RZ Whirlpool Dishwasher SS"))
    assert enriched.row.get("Product Image") == "Whirlpool_WDTS7024RZ.jpg"
    assert enriched.row.get("Specification Sheet") == (
        "Whirlpool_WDTS7024RZ_Specification_Sheet.pdf"
    )


def test_an_asset_name_is_marked_unverified_not_confirmed() -> None:
    """It says where the file should live, not that anyone has checked."""
    enriched = enrich_part(_part(mpn="WDTS7024RZ", desc="WDTS7024RZ Whirlpool Dishwasher SS"))
    provenance = enriched.row.provenance()["Product Image"]
    assert provenance["source"] == "assets.convention"
    assert provenance["confidence"] < 1.0


def test_columns_the_convention_cannot_derive_stay_withheld() -> None:
    """How many alternates exist, and whether the image is a photo, are facts."""
    enriched = enrich_part(_part(mpn="WDTS7024RZ", desc="WDTS7024RZ Whirlpool Dishwasher SS"))
    for column in ("Alternate Image 1", "Actual Image (Yes/No)"):
        assert enriched.row.get(column) == ""
        assert enriched.row.withheld[column]
