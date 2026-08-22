import shared.load_env  # noqa: F401 — must run before Settings()
from app.config import settings as shared_settings
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"
    database_url: str = shared_settings.database_url
    llm_provider: str = shared_settings.llm_provider
    llm_api_key: str | None = shared_settings.llm_api_key
    llm_model: str | None = shared_settings.llm_model

    # Report/file generation phase — Groq primary, Gemini fallback, OpenRouter
    # additional fallback. See shared_settings for the legacy-key mapping.
    groq_api_key: str | None = shared_settings.groq_api_key
    groq_model: str | None = shared_settings.groq_model
    gemini_api_key: str | None = shared_settings.gemini_api_key
    gemini_model: str | None = shared_settings.gemini_model
    openrouter_api_key: str | None = shared_settings.openrouter_api_key
    openrouter_model: str | None = shared_settings.openrouter_model

    internal_service_token: str | None = shared_settings.internal_service_token


settings = Settings()
settings.database_url = shared_settings.database_url
settings.llm_provider = shared_settings.llm_provider
settings.llm_api_key = shared_settings.llm_api_key
settings.llm_model = shared_settings.llm_model
settings.groq_api_key = shared_settings.groq_api_key
settings.groq_model = shared_settings.groq_model
settings.gemini_api_key = shared_settings.gemini_api_key
settings.gemini_model = shared_settings.gemini_model
settings.openrouter_api_key = shared_settings.openrouter_api_key
settings.openrouter_model = shared_settings.openrouter_model
settings.internal_service_token = shared_settings.internal_service_token
