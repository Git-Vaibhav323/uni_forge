from __future__ import annotations

from collections.abc import Generator

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from services.evidence_service.repository import list_attributes, run_extraction
from shared.task_jobs import create_job, find_active, job_to_dict, run_job
from shared.db.models import ProjectRow
from shared.db.session import get_session_factory
from shared.schemas import Attribute

router = APIRouter(prefix="/api/projects", tags=["attributes"])

# The `kind` recorded on a task job for a source re-read.
EXTRACT_KIND = "extract"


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


@router.get("/{project_id}/attributes", response_model=list[Attribute])
def get_attributes(project_id: str, db: Session = Depends(get_db)) -> list[Attribute]:
    _project(db, project_id)
    return list_attributes(db, project_id)


@router.post("/{project_id}/attributes/extract", status_code=202)
def extract_attributes(
    project_id: str,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Queue a re-read of every source on this job. Returns immediately.

    This is the slowest thing the product does — OCR per page, an LLM call for
    replacement discovery, and a network fetch per web source — and it used to
    run inside this request. A 202 with a job id is the honest answer: the work
    has been accepted, it has not been done, and here is where to watch it.

    A second POST while one is already in flight joins the existing job rather
    than starting a second pass over the same documents.
    """
    project = _project(db, project_id)

    existing = find_active(db, project.id, EXTRACT_KIND)
    if existing is not None:
        return job_to_dict(existing)

    job = create_job(db, project.id, EXTRACT_KIND, note="Reading sources")
    project_pk = project.id

    def work(session: Session) -> dict:
        row = session.get(ProjectRow, project_pk)
        if row is None:
            raise RuntimeError("Project was removed before extraction ran")
        attributes = run_extraction(session, row)
        return {"attributeCount": len(attributes)}

    background.add_task(run_job, job.id, work)
    return job_to_dict(job)
