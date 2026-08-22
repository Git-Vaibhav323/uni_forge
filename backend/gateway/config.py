import shared.load_env  # noqa: F401 — must run before Settings()
from app.config import settings as shared_settings
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "development"
    cors_origins: str = (
        "http://localhost:3000,http://localhost:3001,http://localhost:3002,"
        "http://127.0.0.1:3000,http://127.0.0.1:3001,http://127.0.0.1:3002"
    )
    project_service_url: str = "http://localhost:8001"
    file_service_url: str = "http://localhost:8002"
    question_service_url: str = "http://localhost:8003"
    evidence_service_url: str = "http://localhost:8004"
    review_service_url: str = "http://localhost:8005"
    generation_service_url: str = "http://localhost:8008"

    # The gateway is the only service that talks to Postgres directly for
    # something other than proxying — it verifies project ownership itself
    # (see gateway/auth.py) rather than round-tripping to project-service for
    # every proxied call.
    database_url: str = shared_settings.database_url
    supabase_url: str | None = shared_settings.supabase_url
    supabase_jwt_secret: str | None = shared_settings.supabase_jwt_secret
    internal_service_token: str | None = shared_settings.internal_service_token


settings = Settings()
settings.database_url = shared_settings.database_url
settings.supabase_url = shared_settings.supabase_url
settings.supabase_jwt_secret = shared_settings.supabase_jwt_secret
settings.internal_service_token = shared_settings.internal_service_token
