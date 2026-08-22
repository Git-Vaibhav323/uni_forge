from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from services.project_service.config import settings
from services.project_service.routers import projects
from shared.auth import require_internal_caller, warn_if_internal_auth_disabled
from shared.db.session import configure_engine

configure_engine(settings.database_url)
warn_if_internal_auth_disabled("project-service", settings.internal_service_token)

app = FastAPI(title="ForgeData Project Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_internal(request: Request) -> None:
    # Only the gateway may call this service — see shared/auth.py. Everything
    # below trusts X-Forwarded-User-Id only because this dependency already
    # confirmed the request carries the gateway's shared secret.
    require_internal_caller(request, settings.internal_service_token)


app.include_router(projects.router, dependencies=[Depends(_require_internal)])


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "project-service"}
