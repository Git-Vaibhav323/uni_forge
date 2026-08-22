from __future__ import annotations

import os
from collections.abc import Generator

import shared.load_env  # noqa: F401 — must populate os.environ before any config import

# `shared/load_env.py` loads backend/.env with `override=True`, so anything a
# developer configures for real use leaks into the suite. Two settings make
# that actively harmful, so they are neutralised here — before the first
# `app.config` import reads them — and results never depend on local .env
# contents. Individual tests still monkeypatch these freely.
#
# 1. INTERNAL_SERVICE_TOKEN — tests call each service directly through
#    TestClient with no gateway in front to stamp `X-Internal-Auth`.
#    `require_internal_caller` no-ops when unset, but once the token is
#    configured every direct-to-service test fails with 401.
# 2. LLM credentials — with a real provider key present the suite makes live
#    network calls: slow, non-deterministic, and billable. Off is also the
#    baseline a clean checkout runs on.
os.environ["INTERNAL_SERVICE_TOKEN"] = ""
os.environ["LLM_PROVIDER"] = "off"
for _key in ("LLM_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
    os.environ[_key] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import shared.db.models  # noqa: F401 — registers every table on Base.metadata
from shared.db.base import Base
from shared.db.session import configure_engine, use_engine

TEST_DATABASE_URL = __import__("os").environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")


@pytest.fixture(autouse=True)
def _reset_llm_health() -> Generator[None, None, None]:
    # The planner mutes itself after repeated failures; that state is global.
    from shared.llm_ranker import reset_llm_health

    reset_llm_health()
    yield
    reset_llm_health()


@pytest.fixture(scope="session")
def engine():
    if TEST_DATABASE_URL.startswith("sqlite"):
        test_engine = create_engine(
            TEST_DATABASE_URL,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)

    Base.metadata.create_all(bind=test_engine)
    # Bind the global factory to *this* engine, not a second one built from the
    # same URL — background jobs resolve it at runtime and must land in the
    # same database the tests assert against.
    use_engine(test_engine)
    yield test_engine
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session(engine) -> Generator[Session, None, None]:
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection, autocommit=False, autoflush=False)()

    yield session

    session.close()
    # A background job opens its own session on the shared engine and commits.
    # On SQLite's StaticPool that is the same connection, so by the time we get
    # here the outer transaction may already be gone — and whatever the job
    # wrote has been made permanent, outliving the rollback that used to be the
    # only isolation this fixture had.
    if transaction.is_active:
        transaction.rollback()
    connection.close()

    # So isolation is enforced explicitly instead: empty every table, in
    # dependency order, before the next test seeds its own rows.
    with engine.begin() as cleanup:
        for table in reversed(Base.metadata.sorted_tables):
            cleanup.execute(table.delete())


@pytest.fixture
def project_client(engine, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setattr("services.project_service.repository.remove_object", lambda *_args, **_kwargs: None)

    from services.project_service.main import app
    from services.project_service.routers import projects as projects_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[projects_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def file_client(engine, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setattr("services.file_service.storage.put_object", lambda *args, **kwargs: None)
    monkeypatch.setattr("services.file_service.storage.remove_object", lambda *args, **kwargs: None)
    monkeypatch.setattr("services.file_service.storage.ensure_bucket", lambda: None)

    from services.file_service.main import app
    from services.file_service.routers import files as files_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[files_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def evidence_client(engine, db_session: Session) -> Generator[TestClient, None, None]:
    from services.evidence_service.main import app
    from services.evidence_service.routers import attributes as attributes_router
    from services.evidence_service.routers import catalog as catalog_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    # Each router declares its own get_db, so each needs its own override —
    # miss one and it quietly opens a session against the real engine.
    app.dependency_overrides[attributes_router.get_db] = override_get_db
    app.dependency_overrides[catalog_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def review_client(engine, db_session: Session) -> Generator[TestClient, None, None]:
    from services.review_service.main import app
    from services.review_service.routers import reviews as reviews_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[reviews_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def relationship_client(engine, db_session: Session) -> Generator[TestClient, None, None]:
    from services.relationship_service.main import app
    from services.relationship_service.routers import relationships as rel_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[rel_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def vision_client(engine, db_session: Session) -> Generator[TestClient, None, None]:
    from services.vision_service.main import app
    from services.vision_service.routers import vision as vision_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[vision_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def generation_client(
    engine, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    # Artifact bytes are kept in memory so the suite needs no object storage.
    from services.file_service.storage import ObjectNotFoundError

    store: dict[str, bytes] = {}

    def _get(key: str) -> bytes:
        try:
            return store[key]
        except KeyError as exc:
            raise ObjectNotFoundError(key) from exc

    monkeypatch.setattr(
        "services.generation_service.repository._put",
        lambda key, data, content_type: store.__setitem__(key, data),
    )
    monkeypatch.setattr(
        "services.generation_service.repository._get", _get
    )
    monkeypatch.setattr(
        "services.generation_service.repository._remove",
        lambda key: store.pop(key, None),
    )

    from services.generation_service.main import app
    from services.generation_service.routers import outputs as outputs_router


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[outputs_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def question_client(
    engine, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    from services.question_service.main import app
    from services.question_service.routers import questions as questions_router

    monkeypatch.setattr("services.question_service.config.settings.llm_provider", "off")
    monkeypatch.setattr("services.question_service.config.settings.llm_api_key", None)


    # Importing the service ran `configure_engine(settings.database_url)` at
    # module scope, pointing the global factory at the real database. Background
    # jobs resolve that factory at runtime, so it has to come back to the test
    # engine here — after the import, not before.
    use_engine(engine)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[questions_router.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helpers for the asynchronous endpoints
# ---------------------------------------------------------------------------
#
# `POST /outputs` and `POST /attributes/extract` answer 202 with a task-job id
# now; the work runs behind the response. TestClient executes background tasks
# before it hands the response back, so a job is already terminal by the time
# these read it — which keeps the tests synchronous without any polling loop or
# sleep, while still exercising the real queue-and-poll path end to end.


def await_job(client: TestClient, job: dict) -> dict:
    """Read a queued job back and return it, asserting it did not fail."""
    status = client.get(f"/api/jobs/{job['id']}").json()
    assert status["state"] == "succeeded", (
        f"{status['kind']} job ended {status['state']}: {status.get('error')}"
    )
    return status


def print_report(client: TestClient, project_id: str, output_type: str = "") -> dict:
    """Queue a print and return the finished artifact, as GET /outputs shapes it."""
    job = client.post(
        f"/api/projects/{project_id}/outputs", json={"type": output_type}
    ).json()
    return await_job(client, job)["result"]


def run_extract(client: TestClient, project_id: str) -> dict:
    """Queue a source re-read and wait for it to finish."""
    job = client.post(f"/api/projects/{project_id}/attributes/extract").json()
    return await_job(client, job)


def extract_attributes(client: TestClient, project_id: str) -> list[dict]:
    """Queue a re-read and return the resulting attribute list.

    The endpoint used to answer with the attributes directly. It now answers
    with a job, so the record is read back afterwards — which is what a real
    client does too.
    """
    run_extract(client, project_id)
    return client.get(f"/api/projects/{project_id}/attributes").json()
