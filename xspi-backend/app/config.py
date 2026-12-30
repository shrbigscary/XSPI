"""Application configuration loaded from environment variables.

All secrets come from the environment (see .env.example). Nothing in this
module should be hardcoded per-customer or per-game: the platform is fully
multi-tenant and every customer-specific value lives in the database.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Core ---
    SECRET_KEY: str = Field(min_length=16)
    ENV: str = "production"
    DATABASE_URL: str = "sqlite:///xspi.db"

    # --- Token lifetimes ---
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 14
    PHOTON_TOKEN_MINUTES: int = 5
    NONCE_TTL_SECONDS: int = 120

    # --- Platform bootstrap admin (first startup only) ---
    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_PASSWORD: str = ""
    BOOTSTRAP_ADMIN_NAME: str = "Platform Owner"

    # --- External providers ---
    META_GRAPH_BASE_URL: str = "https://graph.oculus.com"
    META_REQUEST_TIMEOUT_SECONDS: int = 10

    # --- Dashboard ---
    DASHBOARD_ENABLED: bool = True

    # --- Logging ---
    LOG_LEVEL: str = "INFO"

    # --- CORS ---
    CORS_ORIGINS: str = ""

    # --- Version tag reported by /health ---
    APP_VERSION: str = "1.0.0"

    @field_validator("ENV")
    @classmethod
    def _validate_env(cls, v: str) -> str:
        if v not in ("development", "production"):
            raise ValueError("ENV must be 'development' or 'production'")
        return v

    @property
    def is_development(self) -> bool:
        return self.ENV == "development"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def sqlalchemy_url(self) -> str:
        """Normalize DATABASE_URL for SQLAlchemy (MySQL defaults to charset utf8mb4)."""
        url = self.DATABASE_URL
        if url.startswith("mysql://"):
            url = "mysql+pymysql://" + url[len("mysql://"):]
        if url.startswith("mysql+pymysql://") and "charset" not in url:
            url += ("&" if "?" in url else "?") + "charset=utf8mb4"
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
