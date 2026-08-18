"""Decide which fields still need a user question — skip established evidence."""

from __future__ import annotations

from shared.db.models import AttributeEvidenceRow, AttributeRow, QuestionRow
from shared.qa import PUBLISHABLE_STATUSES
from shared.risk import requires_review_hold


def _has_citation(evidence: list[AttributeEvidenceRow]) -> bool:
    return any((ev.quote or ev.document_name or "").strip() for ev in evidence)


def field_needs_user_input(
    field: str,
    *,
    goal: str,
    category: str,
    attr: AttributeRow | None,
    evidence: list[AttributeEvidenceRow] | None = None,
) -> bool:
    """True when the Questions tab should still ask about this field."""
    ev = evidence or []
    cited = _has_citation(ev)
    value = (attr.raw_value or "").strip() if attr else ""

    if attr is not None and attr.status in {"conflicting", "needs_review", "not_applicable"}:
        return False

    if (
        attr is not None
        and attr.status in PUBLISHABLE_STATUSES
        and value
        and cited
    ):
        return False

    if attr is not None and attr.status == "unverified":
        return True

    if attr is not None and attr.status == "missing":
        return requires_review_hold(field, goal, category) or not cited

    if attr is None:
        return True

    return attr.status == "missing"


def filter_questions_needing_input(
    questions: list[QuestionRow],
    *,
    goal: str,
    category: str,
    attrs_by_name: dict[str, AttributeRow],
    evidence_by_attr: dict[str, list[AttributeEvidenceRow]],
) -> list[QuestionRow]:
    """Keep only open/answered questions whose field still needs user input."""
    out: list[QuestionRow] = []
    for question in questions:
        if question.status not in {"open", "answered"}:
            continue
        attr = attrs_by_name.get(question.field)
        ev_rows = evidence_by_attr.get(attr.id, []) if attr else []
        if field_needs_user_input(
            question.field,
            goal=goal,
            category=category,
            attr=attr,
            evidence=ev_rows,
        ):
            out.append(question)
    return out


def prioritized_open_fields(
    *,
    goal: str,
    category: str,
    attrs: list[AttributeRow],
    evidence_by_attr: dict[str, list[AttributeEvidenceRow]],
    asked_fields: frozenset[str] | None = None,
) -> list[str]:
    """Field names that would still receive a question (for planners and QA)."""
    asked = asked_fields or frozenset()
    names: list[str] = []
    for attr in attrs:
        if attr.name in asked:
            continue
        ev = evidence_by_attr.get(attr.id, [])
        if field_needs_user_input(
            attr.name,
            goal=goal,
            category=category,
            attr=attr,
            evidence=ev,
        ):
            names.append(attr.name)
    return sorted(names)
