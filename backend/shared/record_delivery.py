"""Render any job's field record into the 252-column delivery format.

Until now the delivery format was reachable only from a catalog feed, because
it was built from `catalog_lines`. Every other goal produced either a PDF or a
narrow goal-specific CSV, so two jobs on the same desk delivered two different
schemas and only one of them matched the client's contract.

This module closes that gap. It takes the record a job actually has — the
established and withheld fields the QA gate already produced — and lays it out
in the same 252 columns. A single-product job becomes one row; a replacement
job becomes one row per candidate it sourced.

Nothing here invents a value. A field with no citation arrives in `withheld`
and is printed as a *label with an empty value*, which is exactly what the
ground-truth rows do for an attribute the category demands but the product does
not state. The blank is the answer.
"""

from __future__ import annotations

import re

from shared.delivery_format import DeliveryRow
from shared.enrichment import assets as asset_stage
from shared.enrichment import descriptions as description_stage
from shared.enrichment.attributes import AttributeSlot, build_slots
from shared.enrichment.classify import classify
from shared.enrichment.tokens import Fact
from shared.output_render import RenderCatalogProduct, RenderField
from shared.vocab.taxonomy import Category

# Record field names that carry identity rather than a specification. They are
# lifted into their own delivery columns instead of occupying attribute slots.
IDENTITY_FIELDS: frozenset[str] = frozenset(
    {"model", "part_number", "mpn", "manufacturer", "brand", "product_name"}
)

# Fields that describe *the job* — which part is being replaced, why, what was
# installed before — rather than the product being delivered.
#
# `replacement_pipeline._promote_candidate_attributes` writes these onto the
# record as `verified` attributes so the QA gate and the narrative renderer can
# read them. That is legitimate. What was not legitimate is them reaching here:
# `_slots` consumes the whole record, so a delivered row came back with
# ATTRIBUTE_LABEL 1..8 reading "Existing Part Number", "Reason For Replacement"
# and friends, where the contract expects category specs like "Voltage Rating".
# Process metadata is not a product attribute, so it never claims a slot.
PROCESS_FIELDS: frozenset[str] = frozenset(
    {
        "existing_part_number",
        "installed_part_description",
        "installed_part_identifier",
        "reason_for_replacement",
        "target_specification",
        "customer_requirement",
        "manufacturer_name",
        "replacement_product_name",
        "replacement_product_part_number",
        "replacement_product_manufacturer",
    }
)

# Anything the attribute slots must never carry.
EXCLUDED_FROM_SLOTS: frozenset[str] = IDENTITY_FIELDS | PROCESS_FIELDS

# Record field name → the label the delivery format prints. Anything absent is
# title-cased, which handles `body_material` → `Body Material` correctly; these
# are the ones where that would read wrong or lose an established term.
LABEL_OVERRIDES: dict[str, str] = {
    "maximum_pressure": "Maximum Working Pressure",
    "max_temperature": "Maximum Temperature",
    "supply_voltage": "Voltage Rating",
    "nominal_size": "Nominal Size",
    "connection_standard": "Connection Standard",
    "body_material": "Material",
    "standard": "Standard",
    "fail_safe_mode": "Fail-Safe Mode",
    "hazardous_area_class": "Hazardous Area Class",
    "chemical_compatibility": "Chemical Compatibility",
    "return_spring_required": "Return Spring",
    "integration_requirements": "Integration Requirements",
    "deployment_region": "Deployment Region",
    "application": "Application",
    "quantity": "Quantity per Package",
}

# Columns the delivery format defines that a job record simply has no source
# for. Withheld with a reason so the blank is explained rather than silent.
_UNSOURCEABLE: dict[str, str] = {
    "UPC": "no GTIN master data on this job",
    "EAN": "no GTIN master data on this job",
    "GTIN": "no GTIN master data on this job",
    "UNSPSC": "no UNSPSC master data available",
    "List Price": "pricing is not part of the evidence record",
    "Country Of Origin": "not stated in any source read for this job",
    "Prop 65": "requires the manufacturer's compliance statement",
    "Warranty": "requires the manufacturer's warranty terms",
    "SDS": "no safety data sheet source connected",
    "Actual Image (Yes/No)": "nobody has opened the image to say whether it is a photo",
}


def display_label(field_name: str) -> str:
    """`'body_material'` → `'Material'`, `'seat_leakage'` → `'Seat Leakage'`."""
    if field_name in LABEL_OVERRIDES:
        return LABEL_OVERRIDES[field_name]
    return " ".join(word.capitalize() for word in re.split(r"[_\s]+", field_name) if word)


def _find(fields: list[RenderField], *names: str) -> RenderField | None:
    lookup = {f.name.casefold(): f for f in fields}
    for name in names:
        hit = lookup.get(name)
        if hit is not None and (hit.value or "").strip():
            return hit
    return None


def _slots(
    established: list[RenderField],
    withheld: list[RenderField],
    category: Category | None,
) -> list[AttributeSlot]:
    """Lay the record out in the category's attribute order.

    Attribute order is a property of the category, not of the product — two
    valves must print the same attribute in the same slot so they can be read
    side by side. That is the same rule the catalog path follows, so this
    reuses `attributes.build_slots` rather than inventing a second ordering.

    A withheld field still becomes a `Fact` with an empty value, which claims
    its slot and prints the label with nothing after it. That is the honest
    output: the question was asked, and no source answered it.
    """
    facts: list[Fact] = []
    seen: set[str] = set()

    def add(field: RenderField, filled: bool) -> None:
        key = field.name.casefold()
        if key in seen or key in EXCLUDED_FROM_SLOTS:
            return
        seen.add(key)
        facts.append(
            Fact(
                label=display_label(field.name),
                value=(field.value or "").strip() if filled else "",
                uom=(field.unit or None) if filled else None,
                confidence=field.confidence if filled else 0.0,
            )
        )

    for field in established:
        add(field, True)
    for field in withheld:
        add(field, False)

    # `build_slots` treats every fact it is handed as filled, so the empty ones
    # are corrected back afterwards — a slot with no value is not evidence.
    slots = build_slots([f for f in facts if f.value], category)
    placed = {slot.label for slot in slots}
    for fact in facts:
        if not fact.value and fact.label not in placed:
            slots.append(
                AttributeSlot(
                    label=fact.label, value="", uom=None, confidence=0.0, filled=False
                )
            )
    return slots


def row_from_record(
    *,
    project_name: str,
    established: list[RenderField],
    withheld: list[RenderField],
) -> DeliveryRow:
    """One product's record, laid out in the delivery columns."""
    row = DeliveryRow()

    mpn_field = _find(established, "model", "part_number", "mpn")
    manufacturer_field = _find(established, "manufacturer")
    brand_field = _find(established, "brand")

    mpn = mpn_field.value.strip() if mpn_field else ""
    manufacturer = manufacturer_field.value.strip() if manufacturer_field else ""
    # A brand is not a manufacturer. Falling back to the manufacturer's legal
    # entity name here produced rows claiming BRAND_NAME "Freud America, Inc."
    # for a part whose brand is "Diablo®" — a stated fact that no source
    # supports. With no brand established the column is withheld instead.
    brand = brand_field.value.strip() if brand_field else ""

    # `Part_Desc` is the feed's own words in a catalog job. The job name is NOT
    # an equivalent: it is unvalidated free text the operator typed to label
    # their work ("hola" during testing), and shipping it as product data put a
    # test string in a delivered column. Only a described product supplies it.
    description_field = _find(established, "product_name", "description", "part_desc")
    if description_field is not None:
        row.set(
            "Part_Desc",
            description_field.value.strip(),
            source=f"record.{description_field.name}",
        )
    else:
        row.withhold(
            "Part_Desc", "no product description was established for this job"
        )
    if mpn:
        row.set("Mfg_Part_Num", mpn, source=f"record.{mpn_field.name}")
        row.set(
            "MANUFACTURER_PART_NUMBER", mpn, source=f"record.{mpn_field.name}"
        )
    else:
        row.withhold("Mfg_Part_Num", "no model or part number was established")

    if manufacturer:
        row.set("MANUFACTURER_NAME", manufacturer, source="record.manufacturer")
    else:
        row.withhold("MANUFACTURER_NAME", "no manufacturer was established")

    if brand:
        row.set("BRAND_NAME", brand, source="record.brand")
    else:
        row.withhold("BRAND_NAME", "no brand was established")

    # The product noun comes from the classifier, the same way it does for a
    # catalog row — guessing it from leftover words produces junk nouns.
    classification = classify(f"{project_name} {mpn}".strip())
    if classification is not None:
        category = classification.category
        source = f"classify.{classification.source}"
        row.set("Dept", category.dept, source=source, confidence=classification.confidence)
        row.set("Class", category.class_name, source=source, confidence=classification.confidence)
        row.set("Fine", category.fine, source=source, confidence=classification.confidence)
        row.set("Classpath", category.classpath, source=source, confidence=classification.confidence)
    else:
        for column in ("Dept", "Class", "Fine", "Classpath"):
            row.withhold(column, "no category matched this job")

    slots = _slots(
        established, withheld, classification.category if classification else None
    )
    for index, slot in enumerate(slots, start=1):
        row.set_attribute(
            slot.label,
            slot.value or None,
            slot.uom,
            source="record",
            confidence=slot.confidence,
            slot=index,
        )

    item_type = classification.category.item_type if classification else ""
    built = description_stage.build(
        description_stage.DescriptionInput(
            item_type=item_type,
            brand=brand or None,
            manufacturer=manufacturer or None,
            series=None,
            mpn=mpn or None,
            with_clause=None,
            slots=tuple(slots),
        )
    )
    for column, value in {
        "MOBILE_DESC": built.mobile,
        "INVOICE_DESC": built.invoice,
        "SHORT_DESC": built.short,
        "LONG_DESC1": built.long,
        "RETAIL_DESC": built.retail,
        "Product Name": built.product_name,
    }.items():
        if value:
            row.set(column, value, source="descriptions", confidence=0.8)
        else:
            row.withhold(column, "not enough established detail to build this description")

    names = asset_stage.asset_names(brand or None, mpn or None)
    for column, filename in names.items():
        row.set(
            column,
            filename,
            source="assets.convention",
            confidence=asset_stage.CONVENTION_CONFIDENCE,
        )
    if not names:
        for column in ("Product Image", "Specification Sheet"):
            row.withhold(column, "no established brand and part number to name an asset")

    for column, reason in _UNSOURCEABLE.items():
        row.withhold(column, reason)

    return row


def row_from_catalog_product(product: RenderCatalogProduct) -> DeliveryRow:
    """One sourced replacement candidate, in the same columns.

    A replacement job's deliverable is a shortlist, so each candidate gets its
    own row rather than being flattened into a paragraph inside one.
    """
    row = DeliveryRow()
    row.set("Part_Desc", product.description, source="catalog")
    if product.part_number:
        row.set("Mfg_Part_Num", product.part_number, source="catalog")
        row.set("MANUFACTURER_PART_NUMBER", product.part_number, source="catalog")
    if product.manufacturer:
        row.set("MANUFACTURER_NAME", product.manufacturer, source="catalog")
    if product.brand:
        row.set("BRAND_NAME", product.brand, source="catalog")
    if product.mfr_url:
        row.set("MFR URL", product.mfr_url, source="catalog.verified", confidence=0.9)

    classification = classify(product.description or "")
    if classification is not None:
        category = classification.category
        source = f"classify.{classification.source}"
        row.set("Dept", category.dept, source=source)
        row.set("Class", category.class_name, source=source)
        row.set("Fine", category.fine, source=source)
        row.set("Classpath", category.classpath, source=source)
        row.set("Product Name", category.item_type, source=source)

    names = asset_stage.asset_names(product.brand or None, product.part_number or None)
    for column, filename in names.items():
        row.set(
            column,
            filename,
            source="assets.convention",
            confidence=asset_stage.CONVENTION_CONFIDENCE,
        )

    for column, reason in _UNSOURCEABLE.items():
        row.withhold(column, reason)
    return row


def _row_mpn(row: DeliveryRow) -> str:
    """The part number a built row identifies itself by, for de-duplication."""
    cell = row.cells.get("Mfg_Part_Num")
    return (cell.value if cell else "").strip().casefold()


def delivery_rows_for_record(
    *,
    project_name: str,
    established: list[RenderField],
    withheld: list[RenderField],
    catalog_products: list[RenderCatalogProduct] | None = None,
) -> list[DeliveryRow]:
    """Every row this job's record delivers, in reading order — one per part.

    The job's own product leads; anything it sourced as a candidate follows.

    A replacement job used to emit both, and they collided: the pipeline
    promotes the winning candidate's identity onto the job record (see
    `replacement_pipeline._promote_candidate_attributes`), so `row_from_record`
    and the first `row_from_catalog_product` described *the same part* and the
    export carried it twice — once well, once badly. The candidate row wins
    that tie: it is built from the sourced catalog entry, so it carries the
    verified `MFR URL` and the real brand, where the record row only has what
    was promoted back onto the job.

    Two rows are still two rows when they are genuinely two parts. Only an
    identical part number collapses, and a row that never established one is
    never merged into another on the strength of a shared blank.
    """
    record_row = row_from_record(
        project_name=project_name,
        established=established,
        withheld=withheld,
    )
    candidate_rows = [row_from_catalog_product(p) for p in (catalog_products or [])]

    rows: list[DeliveryRow] = []
    claimed: set[str] = set()
    for row in [*candidate_rows, record_row]:
        mpn = _row_mpn(row)
        if mpn and mpn in claimed:
            continue
        if mpn:
            claimed.add(mpn)
        rows.append(row)

    # Reading order is the job's own product first, then what it sourced —
    # restored here because de-duplication above walks candidates first.
    rows.sort(key=lambda row: 0 if row is record_row else 1)
    return rows
