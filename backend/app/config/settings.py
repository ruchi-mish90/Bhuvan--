"""
Central application configuration.

All values are read from environment variables (.env in local dev, real
env vars in Docker/production). Nothing here should be hardcoded secrets.
"""
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- App ----
    APP_NAME: str = "Climate Disaster Intelligence Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api"
    SECRET_KEY: str = "change-me-super-secret"

    # ---- CORS ----
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://localhost:5175,http://localhost:3000"

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _validate_cors(cls, v: str) -> str:
        return v

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # ---- Supabase ----
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    # Shared-secret key for /api/admin/* endpoints (ingestion trigger, health
    # check). These are operational/maintenance endpoints, not end-user
    # features, so a simple API key is a more appropriate fit than requiring
    # a full Supabase user login. Generate any long random string for this
    # in production; an empty value here means admin endpoints are LOCKED
    # (refuse all requests) rather than silently left open.
    ADMIN_API_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "climate-reports"

    # ---- Database ----
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/postgres"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://postgres:password@localhost:5432/postgres"

    # ---- Redis / Celery ----
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ---- NASA ----
    NASA_API_KEY: str = "DEMO_KEY"
    NASA_POWER_BASE_URL: str = "https://power.larc.nasa.gov/api"
    NASA_FIRMS_BASE_URL: str = "https://firms.modaps.eosdis.nasa.gov/api"
    NASA_GIBS_BASE_URL: str = "https://gibs.earthdata.nasa.gov"
    NASA_EARTHDATA_USERNAME: str = ""
    NASA_EARTHDATA_PASSWORD: str = ""

    # ---- ISRO ----
    ISRO_BHUVAN_BASE_URL: str = "https://bhuvan-app1.nrsc.gov.in/api"
    ISRO_BHUVAN_API_KEY: str = "not-yet-provisioned"
    ISRO_INTEGRATION_MODE: str = "mock"  # mock | live

    # ---- OpenAQ (air quality index) ----
    # Free API key from https://explorer.openaq.org/register — required by
    # OpenAQ's v3 API (sent as the X-API-Key header). Without it, AQI
    # ingestion is skipped and air_quality_index stays null.
    OPENAQ_API_KEY: str = ""
    OPENAQ_BASE_URL: str = "https://api.openaq.org/v3"

    # ---- AI ----
    ANTHROPIC_API_KEY: str = ""
    AI_MODEL: str = "claude-sonnet-5"

    # ---- Misc ----
    LOG_LEVEL: str = "INFO"
    TIMEZONE: str = "Asia/Kolkata"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
