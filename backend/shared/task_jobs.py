"""Run a long operation behind the response that started it.

The rule this enforces: **an HTTP request never waits on unbounded work.**
Extraction OCRs every page, calls the LLM and fetches every web source;
generation re-derives the whole record. Both legitimately take minutes, and
both used to hold the POST open while they did it — which is why the UI looked
frozen and why the gateway had to be given 300-second timeouts to paper over it.

The shape here is deliberately the smallest thing that works:

* one row per operation, in the shared database,
* the work runs in Starlette's threadpool via `BackgroundTasks`,
* the client polls `GET /api/jobs/{id}`.

No broker, no separate worker process, no new infrastructure to run. That is a
real trade — a job dies if the service restarts mid-flight, which is why
`reap_stale_jobs` exists — but it buys the entire latency win without adding a
Redis or a Celery to a project that has neither.

Progress is a state and a note, never a percentage: none of these operations
can measure how far through they are, and inventing a number would be a lie the
user acts on.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from shared.db.models import TaskJobRow
from shared.db.session import get_session_factory

logger = logging.getLogger(__name__)

QUEUED = "queued"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"

ACTIVE_STATES = (QUEUED, RUNNING)

# A job still "running" after this long lost its process — nothing can revive
# it, so it is reported as failed rather than left spinning in the UI forever.
STALE_AFTER = timedelta(minutes=20)


def _job_id() -> str:
    return f"job-{uuid.uuid4().hex[:12]}"


def job_to_dict(row: TaskJobRow) -> dict[str, Any]:
    """The wire shape the frontend polls."""
    return {
        "id": row.id,
        "projectId": row.project_id,
        "kind": row.kind,
        "state": row.state,
        "note": row.note,
        "error": row.error,
        "result": json.loads(row.result_json) if row.result_json else None,
        "createdAt": row.created_at.isoformat() if row.created_at else None,
        "startedAt": row.started_at.isoformat() if row.started_at else None,
        "finishedAt": row.finished_at.isoformat() if row.finished_at else None,
    }


def find_active(db: Session, project_id: str, kind: str) -> TaskJobRow | None:
    """An operation of this kind already in flight for this job, if any.

    This is what makes the endpoints idempotent under a double click: the
    second POST joins the first job instead of starting a second extraction
    over the same documents.
    """
    return db.scalars(
        select(TaskJobRow)
        .where(
            TaskJobRow.project_id == project_id,
            TaskJobRow.kind == kind,
            TaskJobRow.state.in_(ACTIVE_STATES),
        )
        .order_by(TaskJobRow.created_at.desc())
    ).first()


def create_job(db: Session, project_id: str, kind: str, *, note: str | None = None) -> TaskJobRow:
    row = TaskJobRow(
        id=_job_id(),
        project_id=project_id,
        kind=kind,
        state=QUEUED,
        note=note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_job(db: Session, job_id: str) -> TaskJobRow | None:
    row = db.get(TaskJobRow, job_id)
    if row is not None and row.state == RUNNING and _is_stale(row):
        _mark_stale(db, row)
    return row


def _is_stale(row: TaskJobRow) -> bool:
    started = row.started_at or row.created_at
    if started is None:
        return False
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - started > STALE_AFTER


def _mark_stale(db: Session, row: TaskJobRow) -> None:
    row.state = FAILED
    row.error = (
        "The worker handling this stopped before it finished. "
        "Nothing was saved — start it again."
    )
    row.finished_at = datetime.now(timezone.utc)
    db.commit()


def reap_stale_jobs(db: Session) -> int:
    """Fail anything left running by a process that died. Called on startup."""
    cutoff = datetime.now(timezone.utc) - STALE_AFTER
    result = db.execute(
        update(TaskJobRow)
        .where(TaskJobRow.state.in_(ACTIVE_STATES), TaskJobRow.created_at < cutoff)
        .values(
            state=FAILED,
            error="Interrupted by a service restart. Nothing was saved — start it again.",
            finished_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount:
        db.commit()
        logger.info("Reaped %s stale task jobs", result.rowcount)
    return result.rowcount or 0


def run_job(job_id: str, work: Callable[[Session], Any]) -> None:
    """Execute one job to completion. Runs in Starlette's threadpool.

    Opens its own session on purpose: the request that queued this job has
    already returned and closed its session, so borrowing it would use a
    connection that is gone.

    Every failure is caught. A background task that raises disappears into the
    server log and leaves the row stuck at `running` forever, which is exactly
    the dead-UI problem this module exists to remove — so the exception is
    recorded on the row where the client polling it will actually see it.
    """
    session_factory = get_session_factory()
    db = session_factory()
    try:
        row = db.get(TaskJobRow, job_id)
        if row is None:
            logger.warning("Task job %s vanished before it ran", job_id)
            return
        row.state = RUNNING
        row.started_at = datetime.now(timezone.utc)
        db.commit()

        try:
            result = work(db)
            row = db.get(TaskJobRow, job_id)
            if row is None:
                return
            row.state = SUCCEEDED
            row.result_json = json.dumps(result) if result is not None else None
            row.note = None
            row.finished_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as exc:  # noqa: BLE001 — the point is to record it
            logger.exception("Task job %s failed", job_id)
            db.rollback()
            row = db.get(TaskJobRow, job_id)
            if row is not None:
                row.state = FAILED
                row.error = str(exc) or exc.__class__.__name__
                row.finished_at = datetime.now(timezone.utc)
                db.commit()
    finally:
        db.close()
