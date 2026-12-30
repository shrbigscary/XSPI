"""Application configuration loaded from environment variables (prefix XSPI_)."""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Secrets MUST come from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="XSPI_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Application -----------------------------------------------------
    app_name: str = "XSPI"
    app_version: str = "1.0.0"
    environment: str = "development"  # development | testing | production
    debug: bool = False
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # --- Database ---------------------------------------------------------
    # SQLite for local dev / PythonAnywhere free tier; MySQL for production.
    # Examples:
    #   sqlite:///./xspi.db
    #   mysql+pymysql://user:pass@host:3306/xspi?charset=utf8mb4
    database_url: str = "sqlite:///./xspi.db"
    db_pool_size: int = 10
    db_pool_recycle: int = 280  # seconds; below MySQL wait_timeout defaults

    # --- Security / crypto -----------------------------------------------
    # Generate with: python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "xspi"

    developer_access_token_minutes: int = 15
    developer_refresh_token_days: int = 30
    game_access_token_minutes: int = 15
    game_refresh_token_days: int = 30
    photon_credential_seconds: int = 300

    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536
    argon2_parallelism: int = 2

    # --- Game authentication ---------------------------------------------
    nonce_ttl_seconds: int = 300          # single-use nonce lifetime
    challenge_max_verify_attempts: int = 3
    game_session_idle_timeout_minutes: int = 60
    game_session_absolute_hours: int = 24

    # --- Rate limiting (in-process; single-instance by design) ------------
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 240  # per IP+route bucket
    rate_limit_auth_per_minute: int = 20      # login/register/challenge
    rate_limit_burst_multiplier: float = 2.0

    # --- Email (architecture only; adapters plug in) ----------------------
    email_adapter: str = "console"  # console | smtp | none
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@xspi.local"
    email_verification_token_minutes: int = 60 * 24
    password_reset_token_minutes: int = 60

    # --- Licensing / usage metering ---------------------------------------
    usage_enforcement_enabled: bool = True
    usage_period_day: int = 1  # usage months start on this day
    default_plan_code: str = "free"

    # --- CORS (the dashboards are served same-origin, but keep it
    #     configurable for separately hosted dashboards) -------------------
    cors_origins: List[str] = Field(default_factory=list)

    # --- Platform owner bootstrap -----------------------------------------
    # Set these to provision the first super admin at database init time.
    bootstrap_admin_username: str = ""
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""

    @field_validator("environment")
    @classmethod
    def _validate_environment(cls, value: str) -> str:
        allowed = {"development", "testing", "production"}
        if value not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def _validate_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError(
                "XSPI_JWT_SECRET must be at least 32 characters of entropy "
                '(generate: python -c "import secrets; print(secrets.token_urlsafe(48))")'
            )
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
