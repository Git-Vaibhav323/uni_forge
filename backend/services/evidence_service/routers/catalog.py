from __future__ import annotations

from collections.abc import Generator

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from services.evidence_service.catalog_repository import (
    enrich_project_catalog,
    list_catalog_page,
)
from shared.db.models import ProjectRow
from shared.db.session import get_session_factory
from shared.schemas import CatalogPage, CatalogSummary

router = APIRouter(prefix="/api/projects", tags=["catalog"])


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def _project(db: Session, project_id: str) -> ProjectRow:
    project = db.get(ProjectRow, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.get("/{project_id}/catalog/lines", response_model=CatalogPage)
def get_catalog_lines(
    project_id: str,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> CatalogPage:
    """A page of enriched catalog rows, newest extraction first."""
    _project(db, project_id)
    return list_catalog_page(db, project_id, offset=offset, limit=limit, status=status)


@router.post("/{project_id}/catalog/enrich", response_model=CatalogSummary)
def post_catalog_enrich(project_id: str, db: Session = Depends(get_db)) -> CatalogSummary:
    """Re-run enrichment across every catalog document on the project."""
    project = _project(db, project_id)
    return enrich_project_catalog(db, project)
