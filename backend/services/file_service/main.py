from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from services.file_service.config import settings
from services.file_service.routers import files
from services.file_service.storage import ensure_bucket
from shared.auth import require_internal_caller, warn_if_internal_auth_disabled
from shared.db.session import configure_engine

configure_engine(settings.database_url)
warn_if_internal_auth_disabled("file-service", settings.internal_service_token)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_bucket()
    yield


app = FastAPI(title="ForgeData File Service", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _require_internal(request: Request) -> None:
    require_internal_caller(request, settings.internal_service_token)


app.include_router(files.router, dependencies=[Depends(_require_internal)])


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "file-service"}
