from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from services.review_service.config import settings
from services.review_service.routers import reviews
from shared.auth import require_internal_caller, warn_if_internal_auth_disabled
from shared.db.session import configure_engine

configure_engine(settings.database_url)
warn_if_internal_auth_disabled("review-service", settings.internal_service_token)

app = FastAPI(title="ForgeData Review Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_internal(request: Request) -> None:
    require_internal_caller(request, settings.internal_service_token)


app.include_router(reviews.router, dependencies=[Depends(_require_internal)])


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "review-service"}
