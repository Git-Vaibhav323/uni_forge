"""Read and re-run catalog enrichment for a project.

Enrichment itself is written by `shared/catalog_sync.py` during extraction.
This module serves it back — paged, because a feed is a thousand rows wide by
252 columns and no UI wants that in one response.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.db.models import CatalogLineRow, ProjectRow
from shared.delivery_format import DELIVERY_COLUMNS
from shared.schemas import CatalogLine, CatalogPage, CatalogSummary

# Statuses `shared/enrichment/pipeline.py` assigns.
ENRICHED = "enriched"
PARTIAL = "partial"
NEEDS_REVIEW = "needs_review"
UNCLASSIFIED = "unclassified"


def _loads(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


def row_to_line(row: CatalogLineRow) -> CatalogLine:
    return CatalogLine.model_validate(
        {
            "id": row.id,
            "projectId": row.project_id,
            "documentId": row.document_id,
            "rowIndex": row.row_index,
            "mfgPartNum": row.mfg_part_num,
            "partDesc": row.part_desc or "",
            "partManuf": row.part_manuf or "",
            "dept": row.dept,
            "className": row.class_name,
            "fine": row.fine,
            "classpath": row.classpath,
            "manufacturerName": row.manufacturer_name,
            "brandName": row.brand_name,
            "status": row.enrichment_status,
            "coverage": row.coverage,
            "values": _loads(row.enriched_json, {}),
            "provenance": _loads(row.provenance_json, {}),
            "withheld": _loads(row.withheld_json, {}),
            "notes": _loads(row.notes_json, []),
        }
    )


def summarize(db: Session, project_id: str) -> CatalogSummary:
    """Roll-up computed in the database rather than by loading every row."""
    counts = dict(
        db.execute(
            select(CatalogLineRow.enrichment_status, func.count())
            .where(CatalogLineRow.project_id == project_id)
            .group_by(CatalogLineRow.enrichment_status)
        ).all()
    )
    total = sum(counts.values())

    mean_coverage = (
        db.scalar(
            select(func.avg(CatalogLineRow.coverage)).where(
                CatalogLineRow.project_id == project_id
            )
        )
        or 0.0
    )
    manufacturer_resolved = (
        db.scalar(
            select(func.count()).where(
                CatalogLineRow.project_id == project_id,
                CatalogLineRow.manufacturer_name.is_not(None),
            )
        )
        or 0
    )
    brand_resolved = (
        db.scalar(
            select(func.count()).where(
                CatalogLineRow.project_id == project_id,
                CatalogLineRow.brand_name.is_not(None),
            )
        )
        or 0
    )

    unclassified = counts.get(UNCLASSIFIED, 0)
    return CatalogSummary.model_validate(
        {
            "projectId": project_id,
            "total": total,
            "enriched": counts.get(ENRICHED, 0),
            "partial": counts.get(PARTIAL, 0),
            "needsReview": counts.get(NEEDS_REVIEW, 0),
            "unclassified": unclassified,
            "classified": total - unclassified,
            "manufacturerResolved": manufacturer_resolved,
            "brandResolved": brand_resolved,
            "meanCoverage": float(mean_coverage),
            "columnCount": len(DELIVERY_COLUMNS),
        }
    )


def list_catalog_page(
    db: Session,
    project_id: str,
    *,
    offset: int = 0,
    limit: int = 50,
    status: str | None = None,
) -> CatalogPage:
    """One page of enriched lines, plus the whole-project summary."""
    conditions = [CatalogLineRow.project_id == project_id]
    if status:
        conditions.append(CatalogLineRow.enrichment_status == status)

    total = db.scalar(select(func.count()).where(*conditions)) or 0
    rows = list(
        db.scalars(
            select(CatalogLineRow)
            .where(*conditions)
            .order_by(CatalogLineRow.row_index.asc())
            .offset(max(offset, 0))
            .limit(max(min(limit, 500), 1))
        )
    )

    return CatalogPage(
        summary=summarize(db, project_id),
        lines=[row_to_line(row) for row in rows],
        offset=max(offset, 0),
        limit=limit,
        total=total,
    )


def list_all_lines(db: Session, project_id: str) -> list[CatalogLineRow]:
    """Every line, ordered — used to render the delivery CSV."""
    return list(
        db.scalars(
            select(CatalogLineRow)
            .where(CatalogLineRow.project_id == project_id)
            .order_by(CatalogLineRow.row_index.asc())
        )
    )


def enrich_project_catalog(db: Session, project: ProjectRow) -> CatalogSummary:
    """Re-run extraction, which re-enriches every catalog document."""
    from services.evidence_service.repository import run_extraction

    run_extraction(db, project)
    return summarize(db, project.id)
