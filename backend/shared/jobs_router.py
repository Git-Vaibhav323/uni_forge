"""`GET /api/jobs/{id}` — the polling endpoint for long operations.

Mounted by more than one service because `task_jobs` lives in the shared
database and any service can answer a read against it. That keeps the client
simple: one URL to poll, whichever service started the work.
"""

from __future__ import annotations

from collections.abc import Generator

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from shared.db.session import get_session_factory
from shared.task_jobs import get_job, job_to_dict

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


@router.get("/{job_id}")
def read_job(job_id: str, db: Session = Depends(_db)) -> dict:
    row = get_job(db, job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job_to_dict(row)
