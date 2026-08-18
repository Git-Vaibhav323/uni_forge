"""Persist catalog ingest and brand evaluation results."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from shared.brand_evaluator import CatalogEvaluationResult, evaluate_catalog
from shared.catalog_parser import CatalogPart
from shared.db.models import CatalogLineRow, DocumentRow, ProjectRow
from shared.enrichment import enrich_parts
from shared.llm_ranker import LlmSettings


def _line_id() -> str:
    return f"cat-{uuid.uuid4().hex[:12]}"


def sync_catalog_evaluation(
    db: Session,
    project: ProjectRow,
    document: DocumentRow,
    parts: list[CatalogPart],
    *,
    llm: LlmSettings | None = None,
    verify_sources: bool = False,
) -> CatalogEvaluationResult:
    """Evaluate and enrich catalog rows, replacing this document's lines.

    Delete-and-replace per document, which is what makes a re-scan safe: the
    enrichment is derived from the row, so recomputing it is always correct.
    """
    result = evaluate_catalog(parts)
    enriched_by_row = {
        enriched.part.row_index: enriched for enriched in enrich_parts(parts, llm=llm, verify_sources=verify_sources)
    }
    now = datetime.now(timezone.utc)

    db.execute(
        delete(CatalogLineRow).where(
            CatalogLineRow.project_id == project.id,
            CatalogLineRow.document_id == document.id,
        )
    )

    for ev in result.parts:
        part = ev.part
        enriched = enriched_by_row.get(part.row_index)
        category = enriched.category if enriched else None
        brand = enriched.brand if enriched else None
        db.add(
            CatalogLineRow(
                id=_line_id(),
                project_id=project.id,
                document_id=document.id,
                row_index=part.row_index,
                mfg_part_num=part.mfg_part_num,
                part_desc=part.part_desc,
                e1_brand=part.e1_brand,
                unilog_brand=part.unilog_brand,
                dib_brand=part.dib_brand,
                part_manuf=part.part_manuf,
                e1_brand_norm=part.e1_brand_norm,
                unilog_brand_norm=part.unilog_brand_norm,
                dib_brand_norm=part.dib_brand_norm,
                part_manuf_norm=part.part_manuf_norm,
                evaluation_status=ev.status,
                recommended_brand=ev.recommended_brand,
                brand_source=ev.brand_source,
                findings_json=json.dumps(
                    [
                        {
                            "rule": f.rule,
                            "severity": f.severity,
                            "field": f.field,
                            "message": f.message,
                        }
                        for f in ev.findings
                    ]
                ),
                dept=category.dept if category else None,
                class_name=category.class_name if category else None,
                fine=category.fine if category else None,
                classpath=category.classpath if category else None,
                manufacturer_name=brand.manufacturer_name if brand else None,
                brand_name=brand.brand_name if brand else None,
                enrichment_status=enriched.status if enriched else "unclassified",
                coverage=enriched.coverage() if enriched else 0.0,
                enriched_json=json.dumps(enriched.row.to_row()) if enriched else None,
                provenance_json=json.dumps(enriched.row.provenance()) if enriched else None,
                withheld_json=json.dumps(enriched.row.withheld) if enriched else None,
                notes_json=json.dumps(enriched.notes) if enriched else None,
                created_at=now,
                updated_at=now,
            )
        )

    db.flush()

    # Surface conflict volume on the project for existing dashboards.
    project.conflicts_count = result.summary.conflict + result.summary.needs_review
    project.updated_at = now
    document.status = "processed"
    if document.pages is None:
        document.pages = len(parts)

    return result


def list_catalog_lines(db: Session, project_id: str) -> list[CatalogLineRow]:
    return list(
        db.scalars(
            select(CatalogLineRow)
            .where(CatalogLineRow.project_id == project_id)
            .order_by(CatalogLineRow.row_index.asc())
        ).all()
    )
