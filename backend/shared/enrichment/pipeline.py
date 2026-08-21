"""Compose the stages into one delivery row.

`enrich_part(part)` is the only entry point callers need. It runs
classification, token extraction, brand resolution, attribute ordering and the
description builders, then writes the result into a `DeliveryRow` — recording a
reason for every column it deliberately left blank.

The withheld reasons are the point as much as the values are. The brief calls
noticing gaps a strength, and `context.md` forbids inventing a technical value
outright, so a column this pipeline cannot source says why rather than
disappearing into a sea of empty cells.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from shared.catalog_parser import CatalogPart
from shared.delivery_format import DeliveryRow
from shared.enrichment import assets as asset_stage
from shared.enrichment import attributes as attribute_stage
from shared.enrichment import brands as brand_stage
from shared.enrichment import descriptions as description_stage
from shared.enrichment.classify import Classification, classify, classify_many
from shared.enrichment.tokens import Fact, TokenScan, scan
from shared.llm_ranker import LlmSettings
from shared.vocab.taxonomy import Category

# Row-level verdicts, mirroring the vocabulary `brand_evaluator` already uses.
ENRICHED = "enriched"
PARTIAL = "partial"
NEEDS_REVIEW = "needs_review"
UNCLASSIFIED = "unclassified"

# Columns no amount of description parsing can source. Each is withheld with
# the same reason on every row, which is honest and also makes the coverage
# metric interpretable.
_UNSOURCEABLE: dict[str, str] = {
    "UPC": "no GTIN master data in the source feed",
    "EAN": "no GTIN master data in the source feed",
    "GTIN": "no GTIN master data in the source feed",
    "UNSPSC": "no UNSPSC master data available",
    "List Price": "pricing is not part of the content feed",
    "Country Of Origin": "not stated in any available source",
    "Prop 65": "requires the manufacturer's compliance statement",
    "Standard/Approvals": "requires the manufacturer's certification listing",
    "Warranty": "requires the manufacturer's warranty terms",
    "SDS": "no safety data sheet source connected",
    # How many alternates a part has is a fact about the asset library, not
    # something the naming convention can derive — see `assets.py`.
    "Alternate Image 1": "no digital asset library connected",
    "Alternate Image 2": "no digital asset library connected",
    "Alternate Image 3": "no digital asset library connected",
    "Alternate Image 4": "no digital asset library connected",
    "Actual Image (Yes/No)": "nobody has opened the image to say whether it is a photo",
}


@dataclass
class EnrichedPart:
    """One catalog row, enriched, with everything needed to explain it."""

    part: CatalogPart
    row: DeliveryRow
    status: str = UNCLASSIFIED
    classification: Classification | None = None
    brand: brand_stage.BrandResolution | None = None
    scan: TokenScan | None = None
    descriptions: description_stage.DescriptionSet | None = None
    notes: list[str] = field(default_factory=list)
    # Set when source verification could not run (unwired/misconfigured fetch
    # provider). Distinct from "verified and found nothing" — the batch runner
    # reports these separately instead of shipping silent blanks.
    source_unavailable: bool = False

    @property
    def category(self) -> Category | None:
        return self.classification.category if self.classification else None

    def coverage(self) -> float:
        return self.row.coverage()


def enrich_parts(
    parts: list[CatalogPart],
    *,
    llm: LlmSettings | None = None,
    verify_sources: bool = False,
    max_workers: int = 1,
) -> list[EnrichedPart]:
    """Enrich a whole feed, batching the LLM classification calls.

    Prefer this over looping `enrich_part` when an LLM is configured: one call
    per row would mean a round trip for every description the rules could not
    place, which does not survive contact with a thousand-row feed.

    `max_workers` > 1 enriches rows on a thread pool. It is only worth using
    with `verify_sources`, where each row spends most of its time blocked on
    HTTP with the GIL released — a thousand rows at up to three 30s candidate
    URLs each is hours in sequence. Rows are independent (each builds its own
    `DeliveryRow` and classification is already decided above), so order is the
    only thing that needs preserving, and `executor.map` preserves it.
    """
    classifications = classify_many([part.part_desc for part in parts], llm=llm)
    pairs = list(zip(parts, classifications))

    def run(pair: tuple[CatalogPart, Classification | None]) -> EnrichedPart:
        part, classification = pair
        return enrich_part(
            part,
            classification=classification,
            verify_sources=verify_sources,
        )

    if max_workers > 1 and len(pairs) > 1:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            return list(pool.map(run, pairs))
    return [run(pair) for pair in pairs]


def enrich_part(
    part: CatalogPart,
    *,
    llm: LlmSettings | None = None,
    sku: str | None = None,
    verify_sources: bool = False,
    classification: Classification | None = None,
) -> EnrichedPart:
    """Turn one 6-column feed row into a 252-column delivery row.

    `verify_sources` is off by default: it makes HTTP requests, and a bulk
    enrich over a thousand rows should not quietly fire a thousand of them.

    `classification` lets a caller supply an already-decided category — that is
    how `enrich_parts` reuses one batched LLM call across many rows.
    """
    row = DeliveryRow()
    result = EnrichedPart(part=part, row=row)

    _write_passthrough(row, part, sku)

    scanned = scan(part.part_desc)
    result.scan = scanned

    if classification is None:
        classification = classify(part.part_desc, llm=llm)
    result.classification = classification
    _write_classification(row, classification)

    resolution = brand_stage.resolve(part, is_appliance=_is_appliance(classification))
    result.brand = resolution
    _write_identity(row, part, resolution, scanned)

    if verify_sources:
        source_result = _write_verified_source(row, part, resolution)
        result.source_unavailable = source_result.misconfigured

    slots = attribute_stage.build_slots(scanned.facts, classification.category if classification else None)
    _write_attributes(row, slots)

    descriptions = description_stage.build(
        description_stage.DescriptionInput(
            item_type=_item_type(classification),
            brand=resolution.brand_name,
            manufacturer=resolution.manufacturer_name,
            series=_series(scanned),
            mpn=part.mfg_part_num or scanned.part_number,
            with_clause=scanned.with_text,
            slots=tuple(slots),
        )
    )
    result.descriptions = descriptions
    _write_descriptions(row, descriptions)
    _write_with(row, scanned)
    _write_assets(row, part, resolution)

    _write_withheld(row)
    result.status = _status(result)
    result.notes = _notes(result)
    return result


# ---------------------------------------------------------------------------
# Column writers
# ---------------------------------------------------------------------------


def _write_passthrough(row: DeliveryRow, part: CatalogPart, sku: str | None) -> None:
    """The feed's own columns are reproduced verbatim — they are the input."""
    row.set("Mfg_Part_Num", part.mfg_part_num, source="input")
    row.set("Part_Desc", part.part_desc, source="input")
    row.set("E1_Brand", part.e1_brand, source="input")
    row.set("Unilog_Brand", part.unilog_brand, source="input")
    row.set("DIB_Brand", part.dib_brand, source="input")
    row.set("Part_Manuf", part.part_manuf, source="input")
    row.set("MANUFACTURER_PART_NUMBER", part.mfg_part_num, source="input")
    if sku:
        row.set("SKU - MY_PART_NUMBER", sku, source="input")


def _write_classification(row: DeliveryRow, classification: Classification | None) -> None:
    if classification is None:
        for column in ("Dept", "Class", "Fine", "Classpath"):
            row.withhold(column, "no category matched this description")
        return

    category = classification.category
    source = f"classify.{classification.source}"
    row.set("Dept", category.dept, source=source, confidence=classification.confidence)
    row.set("Class", category.class_name, source=source, confidence=classification.confidence)
    row.set("Fine", category.fine, source=source, confidence=classification.confidence)
    row.set("Classpath", category.classpath, source=source, confidence=classification.confidence)


def _write_identity(
    row: DeliveryRow,
    part: CatalogPart,
    resolution: brand_stage.BrandResolution,
    scanned: TokenScan,
) -> None:
    if resolution.manufacturer_name:
        row.set(
            "MANUFACTURER_NAME",
            resolution.manufacturer_name,
            source=f"brands.{resolution.manufacturer_source}",
            confidence=resolution.confidence,
        )
    else:
        row.withhold(
            "MANUFACTURER_NAME",
            "Part_Manuf names a distributor and no manufacturer could be identified"
            if resolution.corrected_distributor
            else "no approved manufacturer matched the source value",
        )

    if resolution.brand_name:
        row.set(
            "BRAND_NAME",
            resolution.brand_name,
            source=f"brands.{resolution.brand_source}",
            confidence=resolution.confidence,
        )
    else:
        row.withhold("BRAND_NAME", "every brand column is a placeholder and no brand was named")

    # `MFR URL` means this product's page on the manufacturer's site, not the
    # manufacturer's home page. We know the domain but not the path, and a
    # plausible-looking URL that 404s is worse than an empty cell, so the
    # column waits for the sources stage to verify a real page.
    if resolution.domain:
        row.withhold(
            "MFR URL",
            f"manufacturer site is {resolution.domain}, but the product page was not verified",
        )
    else:
        row.withhold("MFR URL", "no manufacturer domain on file")


def _write_verified_source(
    row: DeliveryRow,
    part: CatalogPart,
    resolution: brand_stage.BrandResolution,
) -> None:
    """Fill `MFR URL` only with a page that was actually reached and matched."""
    from shared.enrichment.sources import verify_product_page

    result = verify_product_page(resolution.domain, part.mfg_part_num)
    if result.found:
        row.set("MFR URL", result.url, source="sources.verified", confidence=0.9)
    else:
        row.withhold("MFR URL", result.reason)
    return result


def _write_attributes(row: DeliveryRow, slots: list[attribute_stage.AttributeSlot]) -> None:
    for index, slot in enumerate(slots, start=1):
        row.set_attribute(
            slot.label,
            slot.value or None,
            slot.uom,
            source="attributes",
            confidence=slot.confidence,
            slot=index,
        )


def _write_descriptions(row: DeliveryRow, built: description_stage.DescriptionSet) -> None:
    mapping = {
        "MOBILE_DESC": built.mobile,
        "INVOICE_DESC": built.invoice,
        "SHORT_DESC": built.short,
        "LONG_DESC1": built.long,
        "RETAIL_DESC": built.retail,
        "Product Name": built.product_name,
        "MARKETING_DESCRIPTION": built.marketing,
    }
    for column, value in mapping.items():
        if value:
            row.set(column, value, source="descriptions", confidence=0.8)
        else:
            row.withhold(column, "not enough recovered detail to build this description")

    if built.features:
        row.set_features(built.features, source="descriptions", confidence=0.7)


def _write_with(row: DeliveryRow, scanned: TokenScan) -> None:
    """`With` carries what the row says ships with the part, `w/…` in the feed."""
    if scanned.with_text:
        row.set("With", scanned.with_text, source="tokens.with_clause", confidence=0.8)
    else:
        row.withhold("With", "the description names nothing shipping with the part")


def _write_assets(
    row: DeliveryRow,
    part: CatalogPart,
    resolution: brand_stage.BrandResolution,
) -> None:
    """Name the product image and spec sheet from the delivery naming convention."""
    names = asset_stage.asset_names(resolution.brand_name, part.mfg_part_num)
    if not names:
        for column in ("Product Image", "Specification Sheet"):
            row.withhold(column, "no resolved brand to build an asset name from")
        return

    for column, filename in names.items():
        row.set(
            column,
            filename,
            source="assets.convention",
            confidence=asset_stage.CONVENTION_CONFIDENCE,
        )


def _write_withheld(row: DeliveryRow) -> None:
    for column, reason in _UNSOURCEABLE.items():
        row.withhold(column, reason)


# ---------------------------------------------------------------------------
# Derived bits
# ---------------------------------------------------------------------------


def _is_appliance(classification: Classification | None) -> bool:
    """Model-number prefixes are only trustworthy inside appliances."""
    return classification is not None and classification.category.dept == "Appliances"


def _item_type(classification: Classification | None) -> str:
    """The product noun, which only the category can supply.

    Guessing it from leftover words produced junk nouns — `Multi Cct`,
    `Bttl Opener` — that then propagated into all five descriptions. An
    unclassified row builds no descriptions instead, which is the honest
    outcome and the one the coverage metric should show.
    """
    return classification.category.item_type if classification is not None else ""


def _series(scanned: TokenScan) -> str | None:
    fact: Fact | None = scanned.by_label("Series")
    return fact.value if fact else None


def _status(result: EnrichedPart) -> str:
    if result.classification is None:
        return UNCLASSIFIED
    evaluation = result.brand.evaluation if result.brand else None
    if evaluation is not None and evaluation.status in {"conflict", "needs_review"}:
        return NEEDS_REVIEW
    if result.brand and result.brand.corrected_distributor and not result.brand.resolved:
        return NEEDS_REVIEW
    if result.descriptions and result.descriptions.violations:
        return PARTIAL
    if not (result.brand and result.brand.resolved):
        return PARTIAL
    return ENRICHED


def _notes(result: EnrichedPart) -> list[str]:
    notes: list[str] = []
    if result.classification is None:
        notes.append("No category matched; classification columns left blank.")
    elif result.classification.source == "llm":
        notes.append("Category chosen by the model from the approved classpath list.")

    brand = result.brand
    if brand and brand.corrected_distributor:
        if brand.resolved:
            notes.append(
                f"{brand.corrected_distributor} is a distributor; "
                f"manufacturer taken from the description instead."
            )
        else:
            notes.append(
                f"{brand.corrected_distributor} is a distributor and the description "
                f"names no brand, so no manufacturer could be resolved."
            )

    if result.descriptions:
        for column, reason in result.descriptions.violations.items():
            notes.append(f"{column}: {reason}.")
    return notes
