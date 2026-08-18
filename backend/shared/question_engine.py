"""Rule-based + document-aware adaptive question engine.

Layers:
  1. Document-aware adaptive planner (LLM when configured, else extraction gaps)
  2. Evidence pre-fill from M4 attributes (skip known fields)
  3. User answers from questions table (authoritative)
  4. Rule fallback only when adaptive planner returns nothing
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.completeness import GOAL_ONLY, RequiredField, is_satisfied, next_unsatisfied, score_answers
from shared.db.models import AttributeEvidenceRow, AttributeRow, DocumentRow, ProjectRow, QuestionRow
from shared.field_registry import active_required_fields
from shared.llm_ranker import LlmSettings
from shared.question_filter import field_needs_user_input
from shared.scenario_copy import ScenarioContext, enrich_question


# Attribute statuses that may pre-fill a question (never invent).
EVIDENCE_SATISFIES = frozenset({"known", "verified", "derived"})
EVIDENCE_BLOCKS = frozenset({"conflicting", "needs_review"})


@dataclass(frozen=True)
class JobContext:
    project_id: str
    name: str
    goal: str
    category: str
    document_names: tuple[str, ...]
    evidence_values: dict[str, str]
    conflicting_fields: tuple[str, ...]
    user_answers: dict[str, str]

    @property
    def merged_answers(self) -> dict[str, str]:
        """User answers win over evidence when both exist."""
        merged = dict(self.evidence_values)
        merged.update(self.user_answers)
        return merged


def list_question_rows(db: Session, project_id: str) -> list[QuestionRow]:
    return list(
        db.scalars(
            select(QuestionRow)
            .where(QuestionRow.project_id == project_id)
            .order_by(QuestionRow.created_at.asc())
        ).all()
    )


def list_attribute_rows(db: Session, project_id: str) -> list[AttributeRow]:
    return list(
        db.scalars(
            select(AttributeRow)
            .where(AttributeRow.project_id == project_id)
            .order_by(AttributeRow.name.asc())
        ).all()
    )


def evidence_answer_map(attributes: list[AttributeRow]) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in attributes:
        if row.status in EVIDENCE_BLOCKS:
            continue
        if row.status not in EVIDENCE_SATISFIES:
            continue
        value = (row.normalized_value or row.raw_value or "").strip()
        if not value:
            continue
        if row.confidence < 0.5:
            continue
        out[row.name] = value
    return out


def conflicting_field_names(attributes: list[AttributeRow]) -> list[str]:
    return [row.name for row in attributes if row.status in EVIDENCE_BLOCKS]


def user_answers_map(rows: list[QuestionRow]) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in rows:
        if row.answer:
            out[row.field] = row.answer
    return out


def build_job_context(
    db: Session,
    project: ProjectRow,
    question_rows: list[QuestionRow],
    attributes: list[AttributeRow] | None = None,
) -> JobContext:
    if attributes is None:
        attributes = list_attribute_rows(db, project.id)
    documents = list(
        db.scalars(
            select(DocumentRow)
            .where(DocumentRow.project_id == project.id)
            .order_by(DocumentRow.uploaded_at.asc())
        ).all()
    )
    return JobContext(
        project_id=project.id,
        name=project.name,
        goal=project.goal,
        category=project.category,
        document_names=tuple(d.filename for d in documents),
        evidence_values=evidence_answer_map(attributes),
        conflicting_fields=tuple(conflicting_field_names(attributes)),
        user_answers=user_answers_map(question_rows),
    )


def _attribute_snapshots(db: Session, attributes: list[AttributeRow]) -> list:
    from shared.adaptive_questions import AttributeSnapshot

    if not attributes:
        return []
    ev_map: dict[str, list[AttributeEvidenceRow]] = {}
    for row in db.scalars(
        select(AttributeEvidenceRow).where(
            AttributeEvidenceRow.attribute_id.in_([a.id for a in attributes])
        )
    ).all():
        ev_map.setdefault(row.attribute_id, []).append(row)

    snapshots: list[AttributeSnapshot] = []
    for attr in attributes:
        quotes = tuple(
            (ev.quote or "").strip()
            for ev in ev_map.get(attr.id, [])
            if (ev.quote or "").strip()
        )
        snapshots.append(
            AttributeSnapshot(
                name=attr.name,
                status=attr.status,
                raw_value=(attr.raw_value or "").strip(),
                quotes=quotes,
            )
        )
    return snapshots


def _snapshots_from_attributes(attributes: list[AttributeRow]) -> list:
    from shared.adaptive_questions import AttributeSnapshot

    return [
        AttributeSnapshot(
            name=attr.name,
            status=attr.status,
            raw_value=(attr.raw_value or "").strip(),
            quotes=(),
        )
        for attr in attributes
    ]


def active_specs(ctx: JobContext, question_rows: list[QuestionRow] | None = None) -> list[RequiredField]:
    asked = frozenset(row.field for row in (question_rows or []))
    return active_required_fields(
        ctx.goal,
        ctx.category,
        ctx.merged_answers,
        asked_fields=asked,
    )


def completeness_for_job(
    ctx: JobContext,
    question_rows: list[QuestionRow],
    *,
    more_questions_pending: bool = False,
) -> tuple[int, int]:
    answered = sum(
        1
        for row in question_rows
        if row.status == "answered" and is_satisfied(row.answer)
    )
    open_count = sum(1 for row in question_rows if row.status == "open")
    if not more_questions_pending and open_count == 0 and answered > 0:
        return 100, 0
    if not more_questions_pending and open_count == 0 and not answered:
        return 0, 0
    total = answered + open_count + (1 if more_questions_pending else 0)
    blocking = open_count + (1 if more_questions_pending else 0)
    return round(100 * answered / max(total, 1)), blocking


@dataclass(frozen=True)
class NextQuestion:
    spec: RequiredField
    text: str
    why_asked: str
    complete: bool = False


def _from_rules(ctx: JobContext, question_rows: list[QuestionRow]) -> NextQuestion | None:
    specs = active_specs(ctx, question_rows)
    spec = next_unsatisfied(specs, ctx.merged_answers, goal=ctx.goal)
    if spec is None:
        return None
    scenario = ScenarioContext(
        name=ctx.name,
        goal=ctx.goal,
        category=ctx.category,
        document_names=ctx.document_names,
    )
    enriched = enrich_question(spec, scenario)
    return NextQuestion(spec=enriched.spec, text=enriched.text, why_asked=enriched.why_asked)


def _should_skip_field(
    ctx: JobContext,
    field: str,
    attributes: list[AttributeRow],
    evidence_by_attr: dict[str, list[AttributeEvidenceRow]],
) -> bool:
    attr = next((a for a in attributes if a.name == field), None)
    ev = evidence_by_attr.get(attr.id, []) if attr else []
    if is_satisfied(ctx.merged_answers.get(field)):
        return True
    return not field_needs_user_input(
        field,
        goal=ctx.goal,
        category=ctx.category,
        attr=attr,
        evidence=ev,
    )


def pick_next_question(
    ctx: JobContext,
    *,
    db: Session | None = None,
    llm: LlmSettings | None = None,
    question_rows: list[QuestionRow] | None = None,
    attributes: list[AttributeRow] | None = None,
) -> NextQuestion | None:
    """Pick the next question — document-aware for deliverable goals."""
    rows = question_rows or []
    asked_fields = frozenset(row.field for row in rows)
    question_count = len({row.field for row in rows})

    if ctx.goal in GOAL_ONLY:
        from shared.adaptive_questions import plan_adaptive_question

        excerpts: list = []
        snapshots: list = []
        attrs = attributes or []
        evidence_by_attr: dict[str, list[AttributeEvidenceRow]] = {}
        if db is not None:
            attrs = attributes if attributes is not None else list_attribute_rows(db, ctx.project_id)
            from shared.document_text import collect_document_excerpts

            excerpts = collect_document_excerpts(db, ctx.project_id)
            snapshots = _attribute_snapshots(db, attrs)
            for row in db.scalars(
                select(AttributeEvidenceRow).where(
                    AttributeEvidenceRow.attribute_id.in_([a.id for a in attrs])
                )
            ).all():
                evidence_by_attr.setdefault(row.attribute_id, []).append(row)
        elif attributes:
            snapshots = _snapshots_from_attributes(attributes)

        settings = llm or LlmSettings(provider="off", api_key=None)
        plan = plan_adaptive_question(
            settings,
            ctx,
            excerpts=excerpts,
            attributes=snapshots,
            asked_fields=asked_fields,
            question_count=question_count,
        )
        if plan is not None and not plan.complete:
            if _should_skip_field(ctx, plan.spec.field, attrs, evidence_by_attr):
                return NextQuestion(
                    spec=plan.spec,
                    text="",
                    why_asked="",
                    complete=True,
                )
        if plan is not None:
            if plan.complete:
                return NextQuestion(
                    spec=plan.spec,
                    text="",
                    why_asked="",
                    complete=True,
                )
            return NextQuestion(
                spec=plan.spec,
                text=plan.spec.text,
                why_asked=plan.spec.why_asked,
            )
        return None

    return _from_rules(ctx, rows)
