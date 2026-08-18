from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from services.evidence_service.config import settings
from services.evidence_service.routers import attributes, catalog
from shared.db.session import configure_engine

configure_engine(settings.database_url)

app = FastAPI(title="ForgeData Evidence Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(attributes.router)
app.include_router(catalog.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "evidence-service"}
