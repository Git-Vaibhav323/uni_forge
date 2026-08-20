from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shared.db.models import AttributeEvidenceRow, AttributeRow, ProjectRow, TaskJobRow
from shared.task_jobs import STALE_AFTER, find_active, reap_stale_jobs

NOW = datetime.now(timezone.utc)


def _job(db: Session, project_id: str = "prj-job01") -> str:
    db.add(
        ProjectRow(
            id=project_id,
            name="Meridian MFC-GV-100 Gate Valve",
            goal="product_datasheet",
            category="valves",
            status="draft",
            created_at=NOW,
            updated_at=NOW,
        )
    )
    db.add(
        AttributeRow(
            id=f"a-{project_id}",
            project_id=project_id,
            name="maximum_pressure",
            raw_value="285",
            unit="PSI",
            confidence=0.9,
            status="verified",
            risk_level="high",
            updated_at=NOW,
        )
    )
    db.add(
        AttributeEvidenceRow(
            id=f"e-{project_id}",
            attribute_id=f"a-{project_id}",
            document_id="doc-1",
            document_name="datasheet.pdf",
            document_type="pdf",
            page=12,
            quote="285 PSI maximum working pressure",
            value="285",
            unit="PSI",
        )
    )
    db.commit()
    return project_id


# --- the contract -----------------------------------------------------------


def test_printing_accepts_the_work_rather_than_doing_it_inline(
    generation_client: TestClient, db_session: Session
) -> None:
    """202 with a job id — the request must not hold open for the work."""
    project_id = _job(db_session)

    response = generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "product_datasheet"}
    )

    assert response.status_code == 202
    body = response.json()
    assert body["id"].startswith("job-")
    assert body["kind"] == "generate"
    assert body["projectId"] == project_id


def test_the_finished_artifact_arrives_on_the_job(
    generation_client: TestClient, db_session: Session
) -> None:
    """A client that polls to completion never needs a second request."""
    project_id = _job(db_session)
    job = generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "product_datasheet"}
    ).json()

    status = generation_client.get(f"/api/jobs/{job['id']}").json()

    assert status["state"] == "succeeded"
    assert status["error"] is None
    assert status["finishedAt"] is not None
    artifact = status["result"]
    assert artifact["filename"] == f"product_datasheet_{project_id}.csv"
    assert artifact["downloadUrl"] is not None


def test_a_second_click_joins_the_running_job_instead_of_starting_another(
    generation_client: TestClient, db_session: Session
) -> None:
    """Two prints of the same job would race each other over the same record."""
    project_id = _job(db_session)

    first = generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "product_datasheet"}
    ).json()
    # Force the first job back to active so the second POST sees it in flight —
    # TestClient runs background tasks inline, so it has already finished.
    row = db_session.get(TaskJobRow, first["id"])
    assert row is not None
    row.state = "running"
    db_session.commit()

    second = generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "product_datasheet"}
    ).json()

    assert second["id"] == first["id"]
    assert db_session.query(TaskJobRow).count() == 1


def test_a_failure_is_recorded_where_the_client_can_see_it(
    generation_client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A background task that raises must not vanish into the server log.

    That would leave the row at `running` forever — exactly the dead-UI problem
    the queue exists to remove.
    """
    project_id = _job(db_session)
    monkeypatch.setattr(
        "services.generation_service.routers.outputs.generate_output",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("storage is down")),
    )

    job = generation_client.post(
        f"/api/projects/{project_id}/outputs", json={"type": "product_datasheet"}
    ).json()
    status = generation_client.get(f"/api/jobs/{job['id']}").json()

    assert status["state"] == "failed"
    assert "storage is down" in status["error"]
    assert status["finishedAt"] is not None


def test_an_unknown_job_is_404(generation_client: TestClient) -> None:
    assert generation_client.get("/api/jobs/job-nope").status_code == 404


# --- surviving a restart ----------------------------------------------------


def test_a_job_abandoned_by_a_dead_worker_is_reported_failed(
    generation_client: TestClient, db_session: Session
) -> None:
    """Nothing can revive it, so the UI must stop waiting on it."""
    project_id = _job(db_session)
    stale = TaskJobRow(
        id="job-stale01",
        project_id=project_id,
        kind="extract",
        state="running",
        created_at=NOW - STALE_AFTER - timedelta(minutes=5),
        started_at=NOW - STALE_AFTER - timedelta(minutes=5),
    )
    db_session.add(stale)
    db_session.commit()

    status = generation_client.get("/api/jobs/job-stale01").json()

    assert status["state"] == "failed"
    assert "start it again" in status["error"]


def test_the_startup_sweep_clears_interrupted_jobs(db_session: Session) -> None:
    project_id = _job(db_session, "prj-job02")
    db_session.add(
        TaskJobRow(
            id="job-stale02",
            project_id=project_id,
            kind="generate",
            state="queued",
            created_at=NOW - STALE_AFTER - timedelta(hours=1),
        )
    )
    db_session.commit()

    assert reap_stale_jobs(db_session) == 1
    db_session.expire_all()
    assert db_session.get(TaskJobRow, "job-stale02").state == "failed"


def test_a_fresh_job_is_left_alone_by_the_sweep(db_session: Session) -> None:
    """The sweep must not kill work that is legitimately still running."""
    project_id = _job(db_session, "prj-job03")
    db_session.add(
        TaskJobRow(
            id="job-fresh",
            project_id=project_id,
            kind="extract",
            state="running",
            created_at=NOW,
            started_at=NOW,
        )
    )
    db_session.commit()

    assert reap_stale_jobs(db_session) == 0
    assert find_active(db_session, project_id, "extract") is not None
