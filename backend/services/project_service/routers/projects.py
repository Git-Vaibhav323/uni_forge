from __future__ import annotations

from collections.abc import Generator

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from services.project_service.repository import create_project as create_project_row
from services.project_service.repository import delete_project as delete_project_row
from services.project_service.repository import get_project as get_project_row
from services.project_service.repository import list_projects as list_project_rows
from shared.auth import forwarded_user_id
from shared.db.session import get_session_factory
from shared.schemas import Project, ProjectCreateInput

router = APIRouter(prefix="/api/projects", tags=["projects"])


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def _current_user_id(request: Request) -> str | None:
    """The identity the gateway already verified (see shared/auth.py).

    This service never sees the frontend directly — the internal-auth
    dependency on this router's `include_router(...)` call already refused
    anything that did not come through the gateway — so the header itself is
    trustworthy here. `None` only when auth is not configured at all, which
    keeps a bare local dev setup working exactly as before.
    """
    return forwarded_user_id(request)


@router.get("", response_model=list[Project])
def list_projects(request: Request, db: Session = Depends(get_db)) -> list[Project]:
    return list_project_rows(db, _current_user_id(request))


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str, request: Request, db: Session = Depends(get_db)) -> Project:
    project = get_project_row(db, project_id, _current_user_id(request))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=Project, status_code=201)
def create_project(
    payload: ProjectCreateInput, request: Request, db: Session = Depends(get_db)
) -> Project:
    return create_project_row(db, payload, _current_user_id(request))


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, request: Request, db: Session = Depends(get_db)) -> Response:
    if not delete_project_row(db, project_id, _current_user_id(request)):
        raise HTTPException(status_code=404, detail="Project not found")
    return Response(status_code=204)
