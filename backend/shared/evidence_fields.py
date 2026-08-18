"""Which fields appear on Evidence vs Questions — same job, different breadth."""

from __future__ import annotations

from typing import TYPE_CHECKING

from shared.completeness import COMMON, GOAL_ONLY

if TYPE_CHECKING:
    from shared.question_engine import JobContext

DOCUMENT_EXTRACT_GOALS: frozenset[str] = frozenset(
    {
        "product_datasheet",
        "installation_package",
        "product_configuration",
        "bom_generation",
    }
)


def question_field_names(ctx: JobContext, question_rows=None) -> set[str]:
    """Fields driven by Questions tab — includes every adaptive field asked."""
    from shared.question_engine import active_specs

    return {spec.field for spec in active_specs(ctx, question_rows)}


def allowed_evidence_fields(ctx: JobContext, question_rows=None) -> set[str]:
    """Fields that may exist on the Evidence record for this job."""
    names = question_field_names(ctx, question_rows)
    if ctx.goal in DOCUMENT_EXTRACT_GOALS:
        names |= {spec.field for spec in COMMON}
    return names


def extraction_targets(ctx: JobContext, hits: list, question_rows=None) -> list[str]:
    """Fields to persist after a document re-scan."""
    names = allowed_evidence_fields(ctx, question_rows)
    if ctx.goal in DOCUMENT_EXTRACT_GOALS:
        for hit in hits:
            names.add(hit.field)
    return sorted(names)
