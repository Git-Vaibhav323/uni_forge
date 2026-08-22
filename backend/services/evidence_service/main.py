import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from services.evidence_service.config import settings
from services.evidence_service.routers import attributes, catalog
from shared.auth import require_internal_caller, warn_if_internal_auth_disabled
from shared.db.session import configure_engine, get_session_factory
from shared.jobs_router import router as jobs_router
from shared.task_jobs import reap_stale_jobs

configure_engine(settings.database_url)
warn_if_internal_auth_disabled("evidence-service", settings.internal_service_token)

logger = logging.getLogger(__name__)

app = FastAPI(title="ForgeData Evidence Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_internal(request: Request) -> None:
    require_internal_caller(request, settings.internal_service_token)


app.include_router(attributes.router, dependencies=[Depends(_require_internal)])
app.include_router(catalog.router, dependencies=[Depends(_require_internal)])


app.include_router(jobs_router, dependencies=[Depends(_require_internal)])


@app.on_event("startup")
def _reap_interrupted_jobs() -> None:
    """A job left `running` by a restart can never finish — fail it now.

    Without this the UI polls a row that will never move, which is the same
    dead-interface problem the background queue exists to remove.

    Housekeeping must never stop the service booting: if the table is not
    migrated yet, or the database is briefly unreachable, that is a reason to
    log and carry on, not to take the whole API down.
    """
    try:
        db = get_session_factory()()
    except Exception:
        logger.warning("Skipping stale-job sweep: database not configured")
        return
    try:
        reap_stale_jobs(db)
    except Exception:
        logger.warning("Skipping stale-job sweep", exc_info=True)
    finally:
        db.close()


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "evidence-service"}
