"""The single source of truth for configuration.

Nothing outside this module reads ``os.environ``. Tests and Docker set environment
variables; this object is the only thing that validates and exposes them.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_LOCAL_SECRET = "local-development-secret-key-change-me-please"
_WEAK_SECRETS = {
    _LOCAL_SECRET,
    "secret",
    "changeme",
    "change-me",
    "your_super_secret_key_here",
}
# Demo credentials that are intentionally easy to type. They may only be used in
# production when ALLOW_WEAK_DEMO_CREDENTIALS=true is set explicitly.
_WEAK_SEED_PASSWORDS = {
    "Admin123456",
    "Customer123456",
    "adminService",
    "CustomerService",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    secret_key: str = _LOCAL_SECRET
    database_url: str = "postgresql+psycopg://servicebook:servicebook@localhost:5432/servicebook"
    redis_url: str | None = None

    access_token_ttl_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_ttl_days: int = Field(default=7, ge=1, le=90)
    cookie_secure: bool = False

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    business_timezone: str = "Asia/Kathmandu"
    cancellation_window_hours: int = Field(default=24, ge=0, le=720)
    booking_lead_time_minutes: int = Field(default=60, ge=0, le=10080)
    booking_max_advance_days: int = Field(default=90, ge=1, le=730)

    run_worker_in_api: bool = False
    email_backend: Literal["console", "smtp"] = "console"
    email_max_attempts: int = Field(default=5, ge=1, le=20)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "no-reply@servicebook.app"
    smtp_starttls: bool = True

    metrics_enabled: bool = False
    metrics_token: str | None = None
    log_level: str = "INFO"

    seed_on_start: bool = False
    seed_admin_email: str = "admin@servicebook.app"
    seed_admin_password: str = "adminService"
    seed_customer_email: str = "customer@servicebook.app"
    seed_customer_password: str = "CustomerService"
    # Public demos intentionally ship easy-to-type credentials. Production
    # deployments must opt in explicitly so the defaults stay unsafe by default.
    allow_weak_demo_credentials: bool = False

    rate_limit_enabled: bool = True
    max_request_body_bytes: int = Field(default=1_048_576, ge=1024)
    db_statement_timeout_ms: int = Field(default=10_000, ge=100)
    db_pool_size: int = Field(default=5, ge=1, le=50)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _normalise_database_url(cls, value: str) -> str:
        # Managed providers (Render, Railway, Heroku) hand out bare postgres URLs.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator("secret_key")
    @classmethod
    def _secret_length(cls, value: str) -> str:
        if len(value) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters")
        return value

    @model_validator(mode="after")
    def _production_safety(self) -> Settings:
        if self.environment != "production":
            return self
        problems: list[str] = []
        if self.secret_key in _WEAK_SECRETS or len(self.secret_key) < 32:
            problems.append("SECRET_KEY must be a unique value of at least 32 characters")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS must not contain a wildcard")
        if (
            self.seed_on_start
            and not self.allow_weak_demo_credentials
            and (
                self.seed_admin_password in _WEAK_SEED_PASSWORDS
                or self.seed_customer_password in _WEAK_SEED_PASSWORDS
            )
        ):
            problems.append(
                "seed passwords must be changed (or ALLOW_WEAK_DEMO_CREDENTIALS=true "
                "for a public demo) when SEED_ON_START is used in production"
            )
        if self.metrics_enabled and not self.metrics_token:
            problems.append("METRICS_TOKEN is required when METRICS_ENABLED is true")
        if problems:
            raise ValueError("unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def access_token_ttl_seconds(self) -> int:
        return self.access_token_ttl_minutes * 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
