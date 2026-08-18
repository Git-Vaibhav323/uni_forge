"""Replacement job → candidate products → 252-column catalog rows."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from shared.catalog_parser import CatalogPart
from shared.catalog_sync import sync_catalog_evaluation
from shared.category_catalog import is_industrial_category
from shared.db.models import AttributeEvidenceRow, AttributeRow, CatalogLineRow, CompatibilityFindingRow, DocumentRow, ProjectRow
from shared.enrichment.pipeline import EnrichedPart
from shared.llm_ranker import LlmSettings
from shared.replacement_discovery import (
    REPLACEMENT_CATALOG_DOC_PREFIX,
    build_replacement_criteria,
    discover_replacement_candidates,
    load_catalog_parts_for_project,
    _is_tech_replacement,
)
from shared.replacement_fulfillment import (
    CompatibilityRow,
    build_requirement_profile,
    enrich_tech_replacement_parts,
    _compatibility_matrix,
)

logger = logging.getLogger(__name__)


def replacement_job_needs_catalog(project: ProjectRow, db: Session | None = None) -> bool:
    """All replacement_recommendation jobs should produce delivery records."""
    return project.goal == "replacement_recommendation"


def _replacement_document_id(project_id: str) -> str:
    return f"{REPLACEMENT_CATALOG_DOC_PREFIX}{project_id}"


def _ensure_replacement_document(db: Session, project: ProjectRow) -> DocumentRow:
    doc_id = _replacement_document_id(project.id)
    row = db.get(DocumentRow, doc_id)
    if row is not None:
        return row
    now = datetime.now(timezone.utc)
    row = DocumentRow(
        id=doc_id,
        project_id=project.id,
        filename="replacement-candidates.csv",
        type="catalog",
        status="processed",
        content_hash=f"replacement-{project.id}",
        storage_key=f"{project.id}/replacement/candidates.csv",
        pages=None,
        uploaded_at=now,
    )
    db.add(row)
    db.flush()
    return row


def _line_id() -> str:
    return f"cat-{uuid.uuid4().hex[:12]}"


def _persist_enriched_lines(
    db: Session,
    project: ProjectRow,
    document: DocumentRow,
    enriched: list[EnrichedPart],
) -> list[CatalogLineRow]:
    db.execute(
        delete(CatalogLineRow).where(
            CatalogLineRow.project_id == project.id,
            CatalogLineRow.document_id == document.id,
        )
    )
    now = datetime.now(timezone.utc)
    lines: list[CatalogLineRow] = []
    for item in enriched:
        category = item.category
        brand = item.brand
        db.add(
            CatalogLineRow(
                id=_line_id(),
                project_id=project.id,
                document_id=document.id,
                row_index=item.part.row_index,
                mfg_part_num=item.part.mfg_part_num,
                part_desc=item.part.part_desc,
                e1_brand=item.part.e1_brand,
                unilog_brand=item.part.unilog_brand,
                dib_brand=item.part.dib_brand,
                part_manuf=item.part.part_manuf,
                e1_brand_norm=item.part.e1_brand_norm,
                unilog_brand_norm=item.part.unilog_brand_norm,
                dib_brand_norm=item.part.dib_brand_norm,
                part_manuf_norm=item.part.part_manuf_norm,
                evaluation_status="fulfilled",
                recommended_brand=brand.brand_name if brand else None,
                brand_source="replacement_fulfillment",
                findings_json="[]",
                dept=category.dept if category else item.row.get("Dept") or None,
                class_name=category.class_name if category else item.row.get("Class") or None,
                fine=category.fine if category else item.row.get("Fine") or None,
                classpath=category.classpath if category else item.row.get("Classpath") or None,
                manufacturer_name=brand.manufacturer_name if brand else item.row.get("MANUFACTURER_NAME") or None,
                brand_name=brand.brand_name if brand else item.row.get("BRAND_NAME") or None,
                enrichment_status=item.status,
                coverage=item.coverage(),
                enriched_json=json.dumps(item.row.to_row()),
                provenance_json=json.dumps(item.row.provenance()),
                withheld_json=json.dumps(item.row.withheld),
                notes_json=json.dumps(item.notes),
                created_at=now,
                updated_at=now,
            )
        )
    db.flush()
    return list(
        db.scalars(
            select(CatalogLineRow)
            .where(
                CatalogLineRow.project_id == project.id,
                CatalogLineRow.document_id == document.id,
            )
            .order_by(CatalogLineRow.row_index.asc())
        ).all()
    )


def _persist_tech_compatibility(
    db: Session,
    project: ProjectRow,
    matrix: list[CompatibilityRow],
) -> None:
    if not matrix:
        return
    db.execute(
        delete(CompatibilityFindingRow).where(
            CompatibilityFindingRow.project_id == project.id
        )
    )
    now = datetime.now(timezone.utc)
    for index, row in enumerate(matrix):
        status = row.status if row.status in {"pass", "fail"} else "unknown"
        db.add(
            CompatibilityFindingRow(
                id=f"compat-{uuid.uuid4().hex[:12]}",
                project_id=project.id,
                rule=f"tech_stack_{index}",
                field=row.requirement[:128],
                status=status,
                severity="high" if status == "fail" else "medium",
                required_value=row.requirement,
                rated_value=row.assessment,
                reason=row.assessment,
                evidence_ids_json="[]",
                created_at=now,
            )
        )
    db.flush()


def _promote_candidate_attributes(
    db: Session,
    project: ProjectRow,
    lines: list[CatalogLineRow],
    *,
    incumbent: str = "",
    target: str = "",
) -> None:
    """Write discovered replacement identity onto the job record for PDF + QA."""
    if not lines:
        return
    primary = lines[0]
    now = datetime.now(timezone.utc)
    targets = {
        "existing_part_number": incumbent or primary.mfg_part_num or "",
        "replacement_product_name": target or primary.brand_name or primary.part_desc or "",
        "replacement_product_part_number": primary.mfg_part_num or "",
        "replacement_product_manufacturer": primary.manufacturer_name or primary.part_manuf or "",
        "manufacturer": primary.manufacturer_name or primary.part_manuf or "",
        "manufacturer_name": primary.manufacturer_name or "",
        "model": primary.mfg_part_num or "",
    }
    existing = {
        row.name: row
        for row in db.scalars(
            select(AttributeRow).where(AttributeRow.project_id == project.id)
        ).all()
    }
    doc_id = _replacement_document_id(project.id)
    for name, value in targets.items():
        if not value.strip():
            continue
        attr = existing.get(name)
        if attr is None:
            attr = AttributeRow(
                id=f"attr-{uuid.uuid4().hex[:12]}",
                project_id=project.id,
                name=name,
                raw_value=value,
                normalized_value=value,
                unit=None,
                confidence=0.88,
                status="verified",
                risk_level="medium",
                updated_at=now,
            )
            db.add(attr)
            existing[name] = attr
        else:
            attr.raw_value = value
            attr.normalized_value = value
            attr.status = "verified"
            attr.confidence = max(attr.confidence, 0.88)
            attr.updated_at = now

        db.flush()
        if not db.scalar(
            select(AttributeEvidenceRow).where(
                AttributeEvidenceRow.attribute_id == attr.id,
                AttributeEvidenceRow.document_id == doc_id,
            )
        ):
            db.add(
                AttributeEvidenceRow(
                    id=f"ev-{uuid.uuid4().hex[:12]}",
                    attribute_id=attr.id,
                    document_id=doc_id,
                    document_name="Replacement candidate catalog",
                    document_type="catalog",
                    page=1,
                    quote=f"Candidate: {primary.part_desc or primary.mfg_part_num}",
                    value=value,
                    unit=None,
                )
            )


def persist_replacement_candidates(
    db: Session,
    project: ProjectRow,
    parts: list[CatalogPart],
    *,
    llm: LlmSettings | None = None,
    document_excerpt: str = "",
) -> list[CatalogLineRow]:
    if not parts:
        return []

    from shared.db.models import AttributeRow, QuestionRow

    attributes = list(
        db.scalars(select(AttributeRow).where(AttributeRow.project_id == project.id)).all()
    )
    question_rows = list(
        db.scalars(select(QuestionRow).where(QuestionRow.project_id == project.id)).all()
    )
    criteria = build_replacement_criteria(
        project=project,
        attributes=attributes,
        question_rows=question_rows,
    )
    profile = build_requirement_profile(
        answers=criteria.answers,
        requirement_text=criteria.requirement_text,
        document_excerpt=document_excerpt,
    )

    document = _ensure_replacement_document(db, project)
    has_uploaded_catalog = bool(load_catalog_parts_for_project(db, project.id))
    use_tech_enrichment = _is_tech_replacement(project) or not has_uploaded_catalog

    if has_uploaded_catalog and not use_tech_enrichment:
        sync_catalog_evaluation(
            db, project, document, parts, llm=llm, verify_sources=True
        )
    else:
        enriched = enrich_tech_replacement_parts(
            parts,
            profile,
            llm=llm,
            document_excerpt=document_excerpt,
        )
        _persist_enriched_lines(db, project, document, enriched)
        _persist_tech_compatibility(db, project, _compatibility_matrix(profile))

    lines = list(
        db.scalars(
            select(CatalogLineRow)
            .where(
                CatalogLineRow.project_id == project.id,
                CatalogLineRow.document_id == document.id,
            )
            .order_by(CatalogLineRow.row_index.asc())
        ).all()
    )
    _promote_candidate_attributes(
        db,
        project,
        lines,
        incumbent=profile.incumbent,
        target=profile.target,
    )
    db.flush()
    return lines


def restore_replacement_compatibility(
    db: Session,
    project: ProjectRow,
    *,
    document_excerpt: str = "",
) -> None:
    """Re-apply tech compatibility after relationship sync clears findings."""
    if not _is_tech_replacement(project):
        return
    from shared.db.models import AttributeRow, QuestionRow

    attributes = list(
        db.scalars(select(AttributeRow).where(AttributeRow.project_id == project.id)).all()
    )
    question_rows = list(
        db.scalars(select(QuestionRow).where(QuestionRow.project_id == project.id)).all()
    )
    criteria = build_replacement_criteria(
        project=project,
        attributes=attributes,
        question_rows=question_rows,
    )
    profile = build_requirement_profile(
        answers=criteria.answers,
        requirement_text=criteria.requirement_text,
        document_excerpt=document_excerpt,
    )
    _persist_tech_compatibility(db, project, _compatibility_matrix(profile))


def run_replacement_pipeline(
    db: Session,
    project: ProjectRow,
    *,
    llm: LlmSettings | None = None,
    document_excerpt: str = "",
) -> int:
    """Discover, enrich, and persist replacement product records. Returns row count."""
    if not replacement_job_needs_catalog(project, db):
        return 0

    try:
        candidates = discover_replacement_candidates(
            db, project, llm=llm, document_excerpt=document_excerpt
        )
        if not candidates:
            logger.info("No replacement candidates discovered for %s", project.id)
            return 0
        lines = persist_replacement_candidates(
            db,
            project,
            candidates,
            llm=llm,
            document_excerpt=document_excerpt,
        )
        return len(lines)
    except Exception:
        logger.exception("Replacement pipeline failed for %s", project.id)
        return 0


def catalog_product_summaries(db: Session, project_id: str) -> list[dict[str, str]]:
    rows = list(
        db.scalars(
            select(CatalogLineRow)
            .where(CatalogLineRow.project_id == project_id)
            .order_by(CatalogLineRow.row_index.asc())
        ).all()
    )
    summaries: list[dict[str, str]] = []
    for row in rows:
        mfr_url = ""
        spec_url = ""
        if row.enriched_json:
            try:
                values = json.loads(row.enriched_json)
                mfr_url = values.get("MFR URL") or values.get("MFR_URL") or ""
                spec_url = values.get("Specification Sheet") or ""
            except json.JSONDecodeError:
                pass
        summaries.append(
            {
                "part_number": row.mfg_part_num or "",
                "description": row.part_desc or "",
                "manufacturer": row.manufacturer_name or row.part_manuf or "",
                "brand": row.brand_name or "",
                "mfr_url": mfr_url,
                "spec_url": spec_url,
                "coverage": f"{100 * (row.coverage or 0):.0f}%",
            }
        )
    return summaries
