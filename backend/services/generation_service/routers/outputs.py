from __future__ import annotations

from collections.abc import Generator
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from services.generation_service.repository import (
    generate_output,
    list_outputs,
    read_output_bytes,
    read_output_preview,
)
from shared.db.models import ProjectRow
from shared.db.session import get_session_factory
from shared.schemas import OutputArtifact, OutputGenerateInput
from shared.task_jobs import create_job, find_active, job_to_dict, run_job

router = APIRouter(prefix="/api", tags=["outputs"])

# The `kind` recorded on a task job for a print.
GENERATE_KIND = "generate"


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


@router.get("/projects/{project_id}/outputs", response_model=list[OutputArtifact])
def get_outputs(project_id: str, db: Session = Depends(get_db)) -> list[OutputArtifact]:
    _project(db, project_id)
    return list_outputs(db, project_id)


@router.post("/projects/{project_id}/outputs", status_code=202)
def post_output(
    project_id: str,
    payload: OutputGenerateInput,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Queue a print. Returns a job id, not the artifact.

    Generating re-derives the whole record, re-runs the QA gate and writes the
    file — on a catalog job that is a thousand rows of work. Holding the POST
    open for it is what made Print look dead.

    The finished artifact arrives on the job's `result`, so a client that polls
    to completion never needs a second request to find out what was produced.
    """
    project = _project(db, project_id)
    output_type = (payload.type or "").strip() or project.goal

    existing = find_active(db, project.id, GENERATE_KIND)
    if existing is not None:
        return job_to_dict(existing)

    job = create_job(db, project.id, GENERATE_KIND, note="Generating report")
    project_pk = project.id

    def work(session: Session) -> dict:
        row = session.get(ProjectRow, project_pk)
        if row is None:
            raise RuntimeError("Project was removed before the report was generated")
        artifact = generate_output(session, row, output_type)
        # `model_dump` keeps the payload identical to what GET /outputs returns,
        # so the client can drop it straight into the list it already holds.
        return artifact.model_dump(by_alias=True, mode="json")

    background.add_task(run_job, job.id, work)
    return job_to_dict(job)


@router.get("/outputs/{output_id}/preview")
def preview_output(output_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        row, content = read_output_preview(db, output_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Output not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None

    return {
        "filename": row.filename,
        "contentType": row.content_type,
        "content": content,
    }


@router.get("/outputs/{output_id}/download")
def download_output(output_id: str, db: Session = Depends(get_db)) -> Response:
    try:
        row, body = read_output_bytes(db, output_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Output not found") from None
    except ValueError as exc:
        # Blocked by QA — there is no file, and inventing one is the whole
        # thing this system refuses to do.
        raise HTTPException(status_code=409, detail=str(exc)) from None

    return Response(
        content=body,
        media_type=row.content_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{quote(row.filename)}"
            )
        },
    )
