from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from shared.bom import BOM_GOALS
from shared.db.models import (
    AttributeEvidenceRow,
    AttributeRow,
    BomLineRow,
    CompatibilityFindingRow,
    DocumentRow,
    OutputRow,
    ProjectRow,
    QuestionRow,
    ReviewItemRow,
)
from shared.output_format import (
    DELIVERY_FORMAT,
    content_type_for_goal,
    output_filename,
    render_artifact,
)
from shared.replacement_pipeline import (
    catalog_product_summaries,
    replacement_job_needs_catalog,
    restore_replacement_compatibility,
    run_replacement_pipeline,
)
from shared.output_render import (
    RenderBomLine,
    RenderCatalogProduct,
    RenderContext,
    RenderField,
    RenderFinding,
    RenderRecommendation,
    render,
)
from shared.qa import PUBLISHABLE_STATUSES, QaResult, evaluate
from shared.question_filter import prioritized_open_fields
from shared.recommendation_engine import RecommendationContext, build_recommendations
from shared.relationship_sync import resolve_relationships
from shared.review_sync import OPEN_STATUSES, sync_reviews
from services.generation_service.config import settings
from shared.document_text import collect_document_excerpts
from shared.llm_ranker import LlmSettings
from shared.solution_engine import EvidenceFact, SolutionContext, build_solution
from shared.schemas import OutputArtifact
from shared.record_sync import sync_record_from_questions


def _output_id() -> str:
    return f"out-{uuid.uuid4().hex[:12]}"


@dataclass(frozen=True)
class _RecordSnapshot:
    established: list[RenderField]
    withheld: list[RenderField]


def _storage_key(project_id: str, output_id: str, filename: str) -> str:
    return f"{project_id}/outputs/{output_id}/{filename}"


def _put(storage_key: str, data: bytes, content_type: str) -> None:
    # Lazy import so this module does not pull object-storage config at import
    # time, and so tests can monkeypatch it. Same pattern as evidence-service.
    from services.file_service.storage import put_object

    put_object(storage_key, data, content_type)


def _get(storage_key: str) -> bytes:
    from services.file_service.storage import get_object

    return get_object(storage_key)


def _remove(storage_key: str) -> None:
    from services.file_service.storage import remove_object

    remove_object(storage_key)


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def row_to_output(row: OutputRow) -> OutputArtifact:
    return OutputArtifact.model_validate(
        {
            "id": row.id,
            "projectId": row.project_id,
            "type": row.type,
            "filename": row.filename,
            "status": row.status,
            "generatedAt": row.generated_at,
            "qaNotes": json.loads(row.qa_notes_json) if row.qa_notes_json else None,
            # Only offered when bytes actually exist.
            "downloadUrl": f"/api/outputs/{row.id}/download" if row.storage_key else None,
            "sizeBytes": row.size_bytes,
        }
    )


def list_outputs(db: Session, project_id: str) -> list[OutputArtifact]:
    rows = db.scalars(
        select(OutputRow)
        .where(OutputRow.project_id == project_id)
        .order_by(OutputRow.created_at.desc())
    ).all()
    return [row_to_output(row) for row in rows]


# ---------------------------------------------------------------------------
# Gathering the record
# ---------------------------------------------------------------------------


def _citations(rows: list[AttributeEvidenceRow]) -> tuple[str, ...]:
    out: list[str] = []
    seen: set[str] = set()
    for row in rows:
        label = f"{row.document_name}, p.{row.page}" if row.page else row.document_name
        if label in seen:
            continue
        seen.add(label)
        out.append(label)
    return tuple(out)


def _answers_map(db: Session, project: ProjectRow) -> dict[str, str]:
    """Merge verified question answers and established attribute values."""
    answers: dict[str, str] = {}
    for row in db.scalars(
        select(QuestionRow)
        .where(QuestionRow.project_id == project.id, QuestionRow.status == "answered")
        .order_by(QuestionRow.created_at.asc())
    ).all():
        if row.answer and row.answer.strip():
            answers[row.field] = row.answer.strip()

    attrs = list(
        db.scalars(select(AttributeRow).where(AttributeRow.project_id == project.id)).all()
    )
    if not attrs:
        return answers

    ev_map: dict[str, list[AttributeEvidenceRow]] = {}
    for row in db.scalars(
        select(AttributeEvidenceRow).where(
            AttributeEvidenceRow.attribute_id.in_([a.id for a in attrs])
        )
    ).all():
        ev_map.setdefault(row.attribute_id, []).append(row)

    for attr in attrs:
        if not ev_map.get(attr.id):
            continue
        if attr.status in PUBLISHABLE_STATUSES and (attr.raw_value or "").strip():
            answers.setdefault(attr.name, attr.raw_value.strip())
    return answers


def _document_names(db: Session, project_id: str) -> tuple[str, ...]:
    rows = db.scalars(
        select(DocumentRow.filename)
        .where(DocumentRow.project_id == project_id)
        .order_by(DocumentRow.uploaded_at.asc())
    ).all()
    return tuple(rows)


def _llm_settings() -> LlmSettings:
    """Report/file generation phase: Groq primary, Gemini fallback, OpenRouter
    as an additional fallback (§5). Only providers with a configured key join
    the chain; `complete_json` walks it in order and stops at the first one
    that returns a usable response. Falls back to the legacy single
    LLM_PROVIDER/LLM_API_KEY when none of the report-specific keys are set,
    so an existing .env with only that pair keeps working unchanged.
    """
    chain: LlmSettings | None = None
    for provider, api_key, model in (
        ("openrouter", settings.openrouter_api_key, settings.openrouter_model),
        ("gemini", settings.gemini_api_key, settings.gemini_model),
        ("groq", settings.groq_api_key, settings.groq_model),
    ):
        if api_key:
            chain = LlmSettings(provider=provider, api_key=api_key, model=model, fallback=chain)
    if chain is not None:
        return chain
    return LlmSettings(
        provider=settings.llm_provider,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )


def _evidence_facts_from_snapshot(snapshot: _RecordSnapshot) -> list[EvidenceFact]:
    from shared.output_render import STATUS_EXPLANATIONS

    facts: list[EvidenceFact] = []
    for field in snapshot.established:
        source = "; ".join(field.citations) if field.citations else ""
        facts.append(
            EvidenceFact(
                name=field.name,
                value=field.value,
                unit=field.unit,
                status=field.status,
                source=source,
            )
        )
    for field in snapshot.withheld:
        source = STATUS_EXPLANATIONS.get(field.status, field.status)
        facts.append(
            EvidenceFact(
                name=field.name,
                value="",
                unit=field.unit,
                status=field.status,
                source=source,
            )
        )
    return facts


def _recommendations_for(
    db: Session,
    project: ProjectRow,
    *,
    snapshot: _RecordSnapshot,
    document_excerpts: list | None = None,
    use_llm: bool = True,
) -> tuple[str | None, list[RenderRecommendation]]:
    excerpts = document_excerpts
    if excerpts is None:
        excerpts = collect_document_excerpts(db, project.id)

    ctx = SolutionContext(
        project_name=project.name,
        goal=project.goal,
        category=project.category,
        answers=_answers_map(db, project),
        evidence=_evidence_facts_from_snapshot(snapshot),
        document_excerpts=excerpts,
        document_names=_document_names(db, project.id),
    )
    rec_ctx = RecommendationContext(
        project_name=project.name,
        goal=project.goal,
        category=project.category,
        answers=ctx.answers,
        document_names=ctx.document_names,
        established_fields=tuple(
            f"{field.name}: {field.display_value()}" for field in snapshot.established
        ),
        withheld_fields=tuple(field.name for field in snapshot.withheld),
    )
    if use_llm:
        result = build_solution(ctx, llm=_llm_settings())
    else:
        result = build_recommendations(rec_ctx)
    if result is None:
        return None, []
    return result.summary, [
        RenderRecommendation(
            area=item.area,
            current_state=item.current_state,
            suggested_change=item.suggested_change,
            priority=item.priority,
            rationale=item.rationale,
        )
        for item in result.items
    ]


def _fetch_attrs_and_evidence(
    db: Session, project_id: str
) -> tuple[list[AttributeRow], dict[str, list[AttributeEvidenceRow]]]:
    attrs = list(
        db.scalars(
            select(AttributeRow)
            .where(AttributeRow.project_id == project_id)
            .order_by(AttributeRow.name.asc())
        ).all()
    )
    ev_map: dict[str, list[AttributeEvidenceRow]] = {}
    if attrs:
        for row in db.scalars(
            select(AttributeEvidenceRow).where(
                AttributeEvidenceRow.attribute_id.in_([a.id for a in attrs])
            )
        ).all():
            ev_map.setdefault(row.attribute_id, []).append(row)
    return attrs, ev_map


def _collect(
    db: Session, project: ProjectRow
) -> tuple[list[RenderField], list[RenderField], list[AttributeRow], dict[str, list[AttributeEvidenceRow]]]:
    attrs, ev_map = _fetch_attrs_and_evidence(db, project.id)

    established: list[RenderField] = []
    withheld: list[RenderField] = []

    for attr in attrs:
        citations = _citations(ev_map.get(attr.id, []))
        item = RenderField(
            name=attr.name,
            value=attr.raw_value or "",
            unit=attr.unit,
            status=attr.status,
            confidence=attr.confidence,
            citations=citations,
        )
        # A value with no citation is never stated as fact, whatever its status.
        if attr.status in PUBLISHABLE_STATUSES and (attr.raw_value or "").strip() and citations:
            established.append(item)
        else:
            withheld.append(item)

    return established, withheld, attrs, ev_map


def run_qa(db: Session, project: ProjectRow) -> tuple[QaResult, _RecordSnapshot]:
    """Re-derive the record, then decide whether it may be printed."""
    sync_record_from_questions(db, project)
    resolve_relationships(db, project)
    sync_reviews(db, project)
    db.flush()

    established, withheld, attrs, ev_map = _collect(db, project)
    snapshot = _RecordSnapshot(established=established, withheld=withheld)

    conflicting = [f.name for f in withheld if f.status == "conflicting"]
    unverified = [f.name for f in withheld if f.status == "unverified"]
    missing = [f.name for f in withheld if f.status in {"missing", "needs_review"}]

    holds = [
        row.field
        for row in db.scalars(
            select(ReviewItemRow).where(ReviewItemRow.project_id == project.id)
        ).all()
        if row.status in OPEN_STATUSES
    ]

    abstained = [
        row.rule
        for row in db.scalars(
            select(CompatibilityFindingRow).where(
                CompatibilityFindingRow.project_id == project.id,
                CompatibilityFindingRow.status == "unknown",
            )
        ).all()
    ]

    unresolved_bom = 0
    if project.goal in BOM_GOALS:
        unresolved_bom = sum(
            1
            for row in db.scalars(
                select(BomLineRow).where(BomLineRow.project_id == project.id)
            ).all()
            if row.status == "missing"
        )

    qa = evaluate(
        conflicting_fields=conflicting,
        pending_holds=holds,
        missing_fields=missing,
        unverified_fields=unverified,
        abstained_rules=abstained,
        unresolved_bom_lines=unresolved_bom,
    )

    # attrs/ev_map already fetched by _collect above — same rows, no writes
    # to either table happened in between, so re-querying here was pure
    # duplicate work.
    pending_fields = prioritized_open_fields(
        goal=project.goal,
        category=project.category,
        attrs=attrs,
        evidence_by_attr=ev_map,
    )
    if pending_fields:
        labels = ", ".join(pending_fields[:6])
        suffix = "…" if len(pending_fields) > 6 else ""
        qa.warnings.append(
            f"{len(pending_fields)} field(s) may still need confirmation: {labels}{suffix}."
        )

    return qa, snapshot


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------


def _build_context(
    db: Session,
    project: ProjectRow,
    qa: QaResult,
    now: datetime,
    *,
    snapshot: _RecordSnapshot,
    document_excerpts: list | None = None,
    use_llm: bool = True,
) -> RenderContext:
    established, withheld = snapshot.established, snapshot.withheld

    bom_lines = [
        RenderBomLine(
            position=row.position,
            role=row.role,
            component=row.component,
            quantity=row.quantity,
            status=row.status,
            reason=row.reason,
        )
        for row in db.scalars(
            select(BomLineRow)
            .where(BomLineRow.project_id == project.id)
            .order_by(BomLineRow.position.asc())
        ).all()
    ]

    findings = [
        RenderFinding(
            rule=row.rule,
            status=row.status,
            required_value=row.required_value,
            rated_value=row.rated_value,
            reason=row.reason,
        )
        for row in db.scalars(
            select(CompatibilityFindingRow)
            .where(CompatibilityFindingRow.project_id == project.id)
            .order_by(CompatibilityFindingRow.rule.asc())
        ).all()
    ]

    summary, recommendations = _recommendations_for(
        db,
        project,
        snapshot=snapshot,
        document_excerpts=document_excerpts,
        use_llm=use_llm,
    )

    catalog_products = [
        RenderCatalogProduct(
            part_number=item["part_number"],
            description=item["description"],
            manufacturer=item["manufacturer"],
            brand=item["brand"],
            mfr_url=item["mfr_url"],
            coverage=item["coverage"],
        )
        for item in catalog_product_summaries(db, project.id)
    ]

    return RenderContext(
        project_id=project.id,
        project_name=project.name,
        goal=project.goal,
        category=project.category,
        generated_at=now,
        established=established,
        withheld=withheld,
        bom_lines=bom_lines,
        findings=findings,
        qa_notes=qa.notes,
        recommendation_summary=summary,
        recommendations=recommendations,
        catalog_products=catalog_products,
    )


def _replace_existing(db: Session, project_id: str, output_type: str) -> None:
    """Regenerating replaces the previous artifact rather than piling up copies."""
    for row in db.scalars(
        select(OutputRow).where(
            OutputRow.project_id == project_id, OutputRow.type == output_type
        )
    ).all():
        if row.storage_key:
            _remove(row.storage_key)
    db.execute(
        delete(OutputRow).where(
            OutputRow.project_id == project_id, OutputRow.type == output_type
        )
    )
    db.flush()


def _render_delivery_csv(db: Session, project_id: str) -> bytes:
    """Build the 252-column delivery CSV from the stored catalog lines.

    Values are replayed from `enriched_json` rather than recomputed, so the
    file always matches what the Catalog view showed. A row the pipeline could
    not enrich still ships — with its feed columns and empty enrichment — since
    dropping it would silently shorten the client's file.
    """
    import csv as _csv
    from io import StringIO

    from shared.db.models import CatalogLineRow
    from shared.delivery_format import DELIVERY_COLUMNS, csv_cell

    rows = list(
        db.scalars(
            select(CatalogLineRow)
            .where(CatalogLineRow.project_id == project_id)
            .order_by(CatalogLineRow.row_index.asc())
        )
    )

    buffer = StringIO()
    writer = _csv.DictWriter(
        buffer,
        fieldnames=list(DELIVERY_COLUMNS),
        extrasaction="ignore",
        # Matches shared/delivery_format.py — see the note there on why a bare
        # newline is the safe choice.
        lineterminator="\n",
    )
    writer.writeheader()
    for row in rows:
        values: dict[str, str] = {}
        if row.enriched_json:
            try:
                values = json.loads(row.enriched_json)
            except json.JSONDecodeError:
                values = {}
        writer.writerow(
            {column: csv_cell(values.get(column, "")) for column in DELIVERY_COLUMNS}
        )
    return buffer.getvalue().encode("utf-8")


def _generate_delivery_format(
    db: Session, project: ProjectRow, output_type: str
) -> OutputArtifact:
    """Export the enriched catalog. Bypasses the job QA gate deliberately.

    The QA gate asks whether one job's field record is publishable. A catalog
    export is a thousand independent rows, each already carrying its own
    per-cell abstention and withheld reasons, so a single pass/fail verdict
    over the job would be the wrong question. What can block it is having
    nothing to export.
    """
    from shared.db.models import CatalogLineRow

    now = datetime.now(timezone.utc)
    output_id = _output_id()
    filename = output_filename(output_type, project.id)
    content_type = content_type_for_goal(output_type)

    _replace_existing(db, project.id, output_type)

    line_count = (
        db.scalar(
            select(func.count()).where(CatalogLineRow.project_id == project.id)
        )
        or 0
    )
    if line_count == 0:
        row = OutputRow(
            id=output_id,
            project_id=project.id,
            type=output_type,
            filename=filename,
            status="qa_failed",
            storage_key=None,
            content_type=content_type,
            size_bytes=None,
            qa_notes_json=json.dumps(
                ["No catalog rows on this job. Upload a catalog CSV and run enrichment first."]
            ),
            generated_at=None,
            created_at=now,
        )
        db.add(row)
        db.commit()
        return row_to_output(row)

    body = _render_delivery_csv(db, project.id)
    storage_key = _storage_key(project.id, output_id, filename)
    _put(storage_key, body, content_type)

    unclassified = (
        db.scalar(
            select(func.count()).where(
                CatalogLineRow.project_id == project.id,
                CatalogLineRow.enrichment_status == "unclassified",
            )
        )
        or 0
    )
    needs_review = (
        db.scalar(
            select(func.count()).where(
                CatalogLineRow.project_id == project.id,
                CatalogLineRow.enrichment_status == "needs_review",
            )
        )
        or 0
    )

    notes: list[str] = [f"{line_count} catalog rows exported."]
    if unclassified:
        notes.append(
            f"{unclassified} rows could not be classified; their classification "
            f"and description columns are blank."
        )
    if needs_review:
        notes.append(f"{needs_review} rows need a human decision on brand or manufacturer.")

    row = OutputRow(
        id=output_id,
        project_id=project.id,
        type=output_type,
        filename=filename,
        status="generated",
        storage_key=storage_key,
        content_type=content_type,
        size_bytes=len(body),
        qa_notes_json=json.dumps(notes),
        generated_at=now,
        created_at=now,
    )
    db.add(row)
    project.updated_at = now
    db.commit()
    return row_to_output(row)


def project_has_catalog(db: Session, project_id: str) -> bool:
    """True when this job was fed a catalog CSV rather than datasheets."""
    from shared.db.models import CatalogLineRow

    return bool(
        db.scalar(
            select(func.count()).where(CatalogLineRow.project_id == project_id)
        )
    )


def generate_output(
    db: Session, project: ProjectRow, output_type: str
) -> OutputArtifact:
    """Print the package or record why it could not be printed."""
    if output_type == DELIVERY_FORMAT:
        return _generate_delivery_format(db, project, output_type)

    # A catalog job's deliverable IS the delivery format. Its record describes a
    # thousand different parts, so the single-product report the goal asks for
    # would come out as one "Unidentified item" with every spec unestablished —
    # technically honest, practically useless. The rows are right there; print
    # those instead of a report about a product that does not exist.
    if project_has_catalog(db, project.id):
        return _generate_delivery_format(db, project, DELIVERY_FORMAT)

    # Reused below when building the report context — `collect_document_excerpts`
    # replays cached evidence quotes but falls back to an S3 read + PDF/OCR pass
    # when those are thin, so it is not free. It used to run a second,
    # unconditional time right before `_build_context` even when this branch had
    # already paid for it a moment earlier; now that result is kept.
    document_excerpts: list | None = None
    excerpt_text = ""
    if project.goal == "replacement_recommendation" and replacement_job_needs_catalog(
        project, db
    ):
        document_excerpts = collect_document_excerpts(db, project.id)
        excerpt_text = "\n".join(getattr(ex, "text", "") for ex in document_excerpts[:24])

    # Sync user answers first — fulfillment runs after so catalog-derived identity
    # (manufacturer, part number, URLs) is not overwritten by requirement phrases.
    qa, snapshot = run_qa(db, project)

    catalog_rows = 0
    if project.goal == "replacement_recommendation" and replacement_job_needs_catalog(
        project, db
    ):
        catalog_rows = run_replacement_pipeline(
            db,
            project,
            llm=_llm_settings(),
            document_excerpt=excerpt_text,
        )
        if catalog_rows > 0:
            restore_replacement_compatibility(db, project, document_excerpt=excerpt_text)
            established, withheld, _attrs, _ev_map = _collect(db, project)
            snapshot = _RecordSnapshot(established=established, withheld=withheld)
        db.flush()
    if document_excerpts is None:
        document_excerpts = collect_document_excerpts(db, project.id)
    now = datetime.now(timezone.utc)
    output_id = _output_id()
    filename = output_filename(output_type, project.id)

    _replace_existing(db, project.id, output_type)

    if not qa.passed:
        row = OutputRow(
            id=output_id,
            project_id=project.id,
            type=output_type,
            filename=filename,
            status="qa_failed",
            storage_key=None,
            content_type=content_type_for_goal(output_type),
            size_bytes=None,
            qa_notes_json=json.dumps(qa.notes),
            generated_at=None,
            created_at=now,
        )
        db.add(row)
        db.commit()
        if catalog_rows > 0:
            _generate_delivery_format(db, project, DELIVERY_FORMAT)
        return row_to_output(row)

    report_context = _build_context(
        db,
        project,
        qa,
        now,
        snapshot=snapshot,
        document_excerpts=document_excerpts,
    )
    body, filename, content_type = render_artifact(report_context)
    storage_key = _storage_key(project.id, output_id, filename)
    _put(storage_key, body, content_type)

    row = OutputRow(
        id=output_id,
        project_id=project.id,
        type=output_type,
        filename=filename,
        status=qa.status,
        storage_key=storage_key,
        content_type=content_type,
        size_bytes=len(body),
        qa_notes_json=json.dumps(qa.notes) if qa.notes else None,
        generated_at=now,
        created_at=now,
    )
    db.add(row)

    project.status = "generated"
    project.updated_at = now
    db.commit()

    if catalog_rows > 0:
        _generate_delivery_format(db, project, DELIVERY_FORMAT)

    return row_to_output(row)


def read_output_preview(db: Session, output_id: str) -> tuple[OutputRow, str]:
    """Human-readable preview as markdown even when the stored artifact is PDF."""
    row = db.get(OutputRow, output_id)
    if row is None:
        raise KeyError(output_id)
    if not row.storage_key:
        raise ValueError("This output was blocked by QA and has no file")

    if row.content_type.startswith("application/pdf"):
        project = db.get(ProjectRow, row.project_id)
        if project is None:
            raise ValueError("Project for this output no longer exists")
        qa, snapshot = run_qa(db, project)
        document_excerpts = collect_document_excerpts(db, project.id)
        generated_at = row.generated_at or datetime.now(timezone.utc)
        context = _build_context(
            db,
            project,
            qa,
            generated_at,
            snapshot=snapshot,
            document_excerpts=document_excerpts,
            use_llm=False,
        )
        return row, render(context)

    _, body = read_output_bytes(db, output_id)
    return row, body.decode("utf-8")


def read_output_bytes(db: Session, output_id: str) -> tuple[OutputRow, bytes]:
    from services.file_service.storage import ObjectNotFoundError

    row = db.get(OutputRow, output_id)
    if row is None:
        raise KeyError(output_id)
    if not row.storage_key:
        raise ValueError("This output was blocked by QA and has no file")
    try:
        return row, _get(row.storage_key)
    except ObjectNotFoundError as exc:
        raise ValueError(
            "This output file is no longer available. Print again to regenerate it."
        ) from exc
