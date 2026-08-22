from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

import shared.load_env  # noqa: F401
from shared.load_env import database_url_from_parts


class Settings(BaseSettings):
    # Env is loaded in shared.load_env with interpolate=False. Do not load
    # .env again here — python-dotenv would expand % in the password and
    # DATABASE_URL would fall back to localhost.
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"
    database_url: str = "postgresql+psycopg://forgedata:forgedata@localhost:5433/forgedata"
    postgres_host: str | None = None
    postgres_port: str = "5432"
    postgres_db: str = "postgres"
    postgres_user: str = "postgres"
    postgres_password: str | None = None
    postgres_sslmode: str = "require"

    # Hybrid question engine — optional LLM ranking (free tier: Gemini or Groq).
    # LLM_PROVIDER=off disables LLM; rules + evidence still apply. This legacy
    # single-provider setting still drives the input phase (question planning,
    # evidence extraction) directly — see shared/llm_ranker.py.
    llm_provider: str = "off"
    llm_api_key: str | None = None
    llm_model: str | None = None

    # Report/file generation phase (services/generation_service): Groq is
    # primary, Gemini is the fallback, OpenRouter is an additional fallback.
    # Independent keys so more than one provider can be configured at once —
    # otherwise there is nothing to fall over to. See
    # services/generation_service/repository.py:_llm_settings.
    groq_api_key: str | None = None
    groq_model: str | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    openrouter_api_key: str | None = None
    openrouter_model: str | None = None

    # Nameplate / image OCR (M7). Default OFF so the stack runs with no system
    # binaries installed — images are simply stored and read no facts, rather
    # than the scan failing. See shared/ocr.py.
    ocr_provider: str = "off"  # off | tesseract | ocrspace | custom
    ocr_api_url: str | None = None
    ocr_api_key: str | None = None
    tesseract_cmd: str | None = None

    # --- Auth (Supabase Auth + Google OAuth) — see shared/auth.py ---
    # The gateway is the only service that verifies the Supabase JWT and the
    # only one a client can reach directly; everything behind it trusts the
    # gateway's identity headers, gated by INTERNAL_SERVICE_TOKEN below.
    supabase_url: str | None = None
    # Project Settings → API → JWT Secret (Legacy). Verifies the HS256 access
    # token Supabase issues on login — no network call needed per request.
    supabase_jwt_secret: str | None = None
    # Shared secret the gateway stamps on every request it forwards
    # (X-Internal-Auth) and every other service checks before trusting the
    # X-Forwarded-User-Id header the gateway also sets. Without this, a
    # service reachable directly (misconfigured network) would accept a
    # spoofed user id from anyone who can reach it — this closes that gap.
    internal_service_token: str | None = None

    @model_validator(mode="after")
    def apply_supabase_parts(self):
        if self.postgres_host and self.postgres_password:
            password = self.postgres_password.strip().strip('"').strip("'")
            self.database_url = database_url_from_parts(
                user=self.postgres_user,
                password=password,
                host=self.postgres_host,
                port=self.postgres_port,
                name=self.postgres_db,
                sslmode=self.postgres_sslmode,
            )
        return self

    @model_validator(mode="after")
    def apply_legacy_llm_key(self):
        """Mirror LLM_PROVIDER/LLM_API_KEY onto the matching per-provider slot.

        An existing .env that only sets the legacy pair (e.g. LLM_PROVIDER=
        gemini, LLM_API_KEY=...) should keep working without duplicating the
        key under GEMINI_API_KEY — this fills that slot in for it, but only
        when the slot is still empty, so a dedicated GROQ_API_KEY/etc. always
        wins.
        """
        legacy_targets = {
            "gemini": ("gemini_api_key", "gemini_model"),
            "groq": ("groq_api_key", "groq_model"),
            "openrouter": ("openrouter_api_key", "openrouter_model"),
        }
        target = legacy_targets.get(self.llm_provider)
        if target and self.llm_api_key:
            key_field, model_field = target
            if not getattr(self, key_field):
                setattr(self, key_field, self.llm_api_key)
            if not getattr(self, model_field):
                setattr(self, model_field, self.llm_model)
        return self


settings = Settings()

CORS_ORIGINS = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
DATABASE_URL = settings.database_url
