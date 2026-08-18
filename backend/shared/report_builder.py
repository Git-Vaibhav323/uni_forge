"""Build evidence-grounded report narrative for output artifacts.

Reports are synthesized from sourced fields, explicit gaps, compatibility
results, and user answers — not generic keyword templates.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field

from shared.output_render import (
    RenderContext,
    RenderField,
    RenderFinding,
    STATUS_EXPLANATIONS,
    goal_title,
)


@dataclass(frozen=True)
class ReportSection:
    title: str
    paragraphs: tuple[str, ...] = ()
    bullets: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReportNarrative:
    executive_summary: str
    sections: tuple[ReportSection, ...] = ()


def _label(name: str) -> str:
    return name.replace("_", " ")


def _field_line(field: RenderField) -> str:
    value = field.display_value()
    if field.citations:
        source = "; ".join(field.citations)
        return f"**{_label(field.name)}**: {value} [Source: {source}]"
    return f"**{_label(field.name)}**: {value} (no citation on record)"


def _gap_line(field: RenderField) -> str:
    why = STATUS_EXPLANATIONS.get(field.status, "Not available.")
    return f"**{_label(field.name)}** — `{field.status}`: {why}"


def _finding_line(finding: RenderFinding) -> str:
    required = finding.required_value or "not specified"
    rated = finding.rated_value or "not on record"
    return (
        f"**{_label(finding.rule)}**: required {required}, "
        f"on record {rated} → `{finding.status}` ({finding.reason})"
    )


def _pick(fields: list[RenderField], *names: str) -> list[RenderField]:
    wanted = {name.lower() for name in names}
    return [field for field in fields if field.name.lower() in wanted]


def _identity_summary(ctx: RenderContext) -> str:
    identity_names = (
        "manufacturer",
        "manufacturer_name",
        "model",
        "part_number",
        "existing_part_number",
        "description",
    )
    hits = _pick(ctx.established, *identity_names)
    if hits:
        return " / ".join(field.display_value() for field in hits)

    missing = _pick(ctx.withheld, *identity_names)
    missing_labels = [_label(field.name) for field in missing if field.status == "missing"]
    if missing_labels:
        joined = ", ".join(missing_labels[:4])
        suffix = "…" if len(missing_labels) > 4 else ""
        return f"{joined}{suffix} not yet sourced"

    return "no product identity fields fully sourced yet"


def _replacement_narrative(ctx: RenderContext) -> ReportNarrative:
    existing = next(
        (field for field in ctx.established + ctx.withheld if field.name == "existing_part_number"),
        None,
    )
    reason = next(
        (field for field in ctx.established + ctx.withheld if field.name == "reason_for_replacement"),
        None,
    )
    replacement_name = next(
        (
            field
            for field in ctx.established + ctx.withheld
            if field.name == "replacement_product_name"
        ),
        None,
    )
    replacement_mpn = next(
        (
            field
            for field in ctx.established + ctx.withheld
            if field.name == "replacement_product_part_number"
        ),
        None,
    )
    replacement_mfr = next(
        (
            field
            for field in ctx.established + ctx.withheld
            if field.name == "replacement_product_manufacturer"
        ),
        None,
    )
    existing_text = existing.display_value() if existing and existing.value else "not recorded"
    reason_text = reason.value if reason and reason.value else "not recorded"

    sourced = len(ctx.established)
    gaps = len(ctx.withheld)

    if ctx.catalog_products:
        product_lines = []
        for product in ctx.catalog_products:
            url = f" [Source: {product.mfr_url}]" if product.mfr_url else ""
            product_lines.append(
                f"**{product.part_number}** — {product.manufacturer} / {product.brand}: "
                f"{product.description} ({product.coverage} catalog coverage){url}"
            )
        executive = (
            f"Replacement product record for **{ctx.project_name}** ({ctx.category}). "
            f"Installed baseline: **{existing_text}**. Driver: {reason_text}. "
            f"{len(ctx.catalog_products)} substitute candidate(s) enriched to the "
            f"252-column delivery format."
        )
    else:
        product_lines = []
        executive = (
            f"This replacement assessment covers **{ctx.project_name}** ({ctx.category}). "
            f"The installed item is recorded as **{existing_text}**. "
            f"Stated driver: {reason_text}. "
            f"{sourced} field(s) are sourced on the record; {gaps} remain unresolved."
        )

    failed_checks = [finding for finding in ctx.findings if finding.status not in {"pass", "unknown"}]
    if failed_checks:
        executive += f" {len(failed_checks)} compatibility check(s) did not pass."

    sections: list[ReportSection] = []

    if ctx.catalog_products:
        sections.append(
            ReportSection(
                title="Recommended replacement products",
                paragraphs=(
                    "Concrete catalog records selected from requirements and enriched "
                    "with manufacturer URLs, attributes, and descriptions. "
                    "See the delivery_format CSV for the full 252-column export.",
                ),
                bullets=tuple(product_lines),
            )
        )

    if ctx.established:
        sections.append(
            ReportSection(
                title="Installed asset — verified record",
                paragraphs=(
                    "The following values are quoted from sources on this job and form "
                    "the baseline for any substitute selection.",
                ),
                bullets=tuple(_field_line(field) for field in ctx.established),
            )
        )

    sections.append(
        ReportSection(
            title="Replacement scope",
            paragraphs=(
                f"**Incumbent:** {existing_text}",
                f"**Why replacement is needed:** {reason_text}",
                *(
                    [
                        f"**Recommended replacement:** {replacement_name.display_value() if replacement_name and replacement_name.value else ctx.catalog_products[0].brand}",
                        f"**Manufacturer:** {replacement_mfr.display_value() if replacement_mfr and replacement_mfr.value else ctx.catalog_products[0].manufacturer}",
                        f"**Part number:** {replacement_mpn.display_value() if replacement_mpn and replacement_mpn.value else ctx.catalog_products[0].part_number}",
                    ]
                    if ctx.catalog_products
                    else [
                        (
                            "A catalog substitute must match or exceed every sourced rating "
                            "below and close every gap before the package can be quoted."
                        ),
                    ]
                ),
            ),
        )
    )

    if ctx.withheld and not ctx.catalog_products:
        sections.append(
            ReportSection(
                title="Gaps blocking substitute selection",
                paragraphs=(
                    "These fields were not stated because no acceptable source exists. "
                    "They must be resolved before naming a replacement part number.",
                ),
                bullets=tuple(_gap_line(field) for field in ctx.withheld),
            )
        )
    elif ctx.withheld and ctx.catalog_products:
        sections.append(
            ReportSection(
                title="Remaining requirements (catalog record still generated)",
                paragraphs=(
                    "The delivery CSV contains enriched replacement product records. "
                    "These requirement fields were not duplicated as product identity rows.",
                ),
                bullets=tuple(_gap_line(field) for field in ctx.withheld[:8]),
            )
        )

    if ctx.findings:
        sections.append(
            ReportSection(
                title="Compatibility assessment",
                paragraphs=("Deterministic rules evaluated against the sourced record.",),
                bullets=tuple(_finding_line(finding) for finding in ctx.findings),
            )
        )

    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def _datasheet_narrative(ctx: RenderContext) -> ReportNarrative:
    identity = _identity_summary(ctx)
    sourced = len(ctx.established)
    gaps = len(ctx.withheld)
    executive = (
        f"Product datasheet for **{ctx.project_name}** ({ctx.category}). "
        f"Identity on record: {identity}. "
        f"{sourced} specification{'s' if sourced != 1 else ''} sourced; "
        f"{gaps} gap{'s' if gaps != 1 else ''} documented."
    )
    sections: list[ReportSection] = []

    if ctx.established:
        sections.append(
            ReportSection(
                title="Verified specifications",
                paragraphs=("Each value below is tied to a document page or user-confirmed answer.",),
                bullets=tuple(_field_line(field) for field in ctx.established),
            )
        )

    if ctx.withheld:
        sections.append(
            ReportSection(
                title="Specification gaps",
                paragraphs=(
                    "Fields listed here were deliberately omitted from the established "
                    "specification because they could not be sourced.",
                ),
                bullets=tuple(_gap_line(field) for field in ctx.withheld),
            )
        )

    if ctx.findings:
        sections.append(
            ReportSection(
                title="Rating checks",
                bullets=tuple(_finding_line(finding) for finding in ctx.findings),
            )
        )

    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def _bom_narrative(ctx: RenderContext) -> ReportNarrative:
    resolved = sum(1 for line in ctx.bom_lines if line.status != "missing")
    missing = len(ctx.bom_lines) - resolved
    executive = (
        f"Bill of materials for **{ctx.project_name}** ({ctx.category}). "
        f"{resolved} line(s) resolved from sourced evidence; {missing} could not be named."
    )
    sections: list[ReportSection] = []

    if ctx.bom_lines:
        bullets = tuple(
            f"Line {line.position} — **{line.component}** ({line.role}), "
            f"qty {line.quantity or '—'}, status `{line.status}`"
            + (f": {line.reason}" if line.reason else "")
            for line in ctx.bom_lines
        )
        sections.append(ReportSection(title="Line items", bullets=bullets))

    if ctx.established:
        sections.append(
            ReportSection(
                title="Assembly identity",
                bullets=tuple(_field_line(field) for field in ctx.established[:8]),
            )
        )

    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def _rfq_narrative(ctx: RenderContext) -> ReportNarrative:
    requirement = next(
        (field for field in ctx.established + ctx.withheld if field.name == "customer_requirement"),
        None,
    )
    quantity = next(
        (field for field in ctx.established + ctx.withheld if field.name == "quantity"),
        None,
    )
    req_text = requirement.value if requirement and requirement.value else "not recorded"
    qty_text = quantity.display_value() if quantity and quantity.value else "not stated"

    executive = (
        f"RFQ response package for **{ctx.project_name}**. "
        f"Customer requirement: {req_text}. Quantity: {qty_text}. "
        f"{len(ctx.established)} line item(s) can be quoted from sourced data."
    )
    sections: list[ReportSection] = [
        ReportSection(
            title="Commercial scope",
            paragraphs=(
                f"**Requirement:** {req_text}",
                f"**Quantity:** {qty_text}",
            ),
        )
    ]
    if ctx.established:
        sections.append(
            ReportSection(
                title="Quotable specifications",
                bullets=tuple(_field_line(field) for field in ctx.established),
            )
        )
    if ctx.withheld:
        sections.append(
            ReportSection(
                title="Lines that cannot be quoted yet",
                bullets=tuple(_gap_line(field) for field in ctx.withheld),
            )
        )
    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def _installation_narrative(ctx: RenderContext) -> ReportNarrative:
    executive = (
        f"Installation package for **{ctx.project_name}** ({ctx.category}). "
        f"{len(ctx.established)} install-relevant field(s) sourced; "
        f"{len(ctx.withheld)} install parameter(s) still missing."
    )
    sections: list[ReportSection] = []
    if ctx.established:
        sections.append(
            ReportSection(
                title="Install parameters on record",
                bullets=tuple(_field_line(field) for field in ctx.established),
            )
        )
    if ctx.withheld:
        sections.append(
            ReportSection(
                title="Install parameters not yet sourced",
                bullets=tuple(_gap_line(field) for field in ctx.withheld),
            )
        )
    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def _generic_narrative(ctx: RenderContext) -> ReportNarrative:
    executive = (
        f"{goal_title(ctx.goal)} for **{ctx.project_name}** ({ctx.category}). "
        f"{len(ctx.established)} sourced field(s); {len(ctx.withheld)} documented gap(s)."
    )
    sections: list[ReportSection] = []
    if ctx.established:
        sections.append(
            ReportSection(
                title="Sourced record",
                bullets=tuple(_field_line(field) for field in ctx.established),
            )
        )
    if ctx.withheld:
        sections.append(
            ReportSection(
                title="Documented gaps",
                bullets=tuple(_gap_line(field) for field in ctx.withheld),
            )
        )
    return ReportNarrative(executive_summary=executive, sections=tuple(sections))


def build_report_narrative(ctx: RenderContext) -> ReportNarrative:
    builders = {
        "replacement_recommendation": _replacement_narrative,
        "product_datasheet": _datasheet_narrative,
        "product_configuration": _datasheet_narrative,
        "bom_generation": _bom_narrative,
        "rfq_response": _rfq_narrative,
        "technical_quotation": _rfq_narrative,
        "installation_package": _installation_narrative,
    }
    builder = builders.get(ctx.goal, _generic_narrative)
    return builder(ctx)
