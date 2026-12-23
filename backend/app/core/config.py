"""Application settings loaded from environment variables and backend/.env."""

from __future__ import annotations

import logging
import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'veritas.db').as_posix()}"

    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=10080, ge=5, le=43200)
    cookie_name: str = "veritas_session"
    cookie_secure: bool = False

    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    upload_dir: str = str(BACKEND_ROOT / "storage" / "uploads")

    # Rate limits (per IP per sliding window)
    rate_limit_auth_requests: int = Field(default=10, ge=1)
    rate_limit_auth_window_seconds: int = Field(default=60, ge=1)
    rate_limit_upload_requests: int = Field(default=20, ge=1)
    rate_limit_upload_window_seconds: int = Field(default=60, ge=1)
    rate_limit_analyze_requests: int = Field(default=10, ge=1)
    rate_limit_analyze_window_seconds: int = Field(default=60, ge=1)

    # External providers (never hardcode keys or model names in logic)
    llm_provider: Literal["gemini", "openai"] = "gemini"
    llm_api_key: str = ""
    llm_model: str = "gemini-3.8-flash"
    vision_provider: Literal["gemini", "openai"] = "gemini"
    openai_api_key: str = ""
    openai_llm_model: str = "gpt-4o-mini"
    openai_vision_model: str = "gpt-4o-mini"
    openai_chat_model: str = "gpt-4o-mini"

    rate_limit_chat_requests: int = Field(default=20, ge=1)
    rate_limit_chat_window_seconds: int = Field(default=60, ge=1)

    search_provider: Literal["tavily", "duckduckgo", "google_cse"] = "tavily"
    search_api_key: str = ""
    google_cse_id: str = ""

    reverse_image_provider: str = ""
    google_cloud_vision_api_key: str = ""

    enable_local_models: bool = False

    scoring_config_path: str = str(BACKEND_ROOT / "config" / "scoring.json")
    source_tiers_config_path: str = str(BACKEND_ROOT / "config" / "source_tiers.json")

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper().strip() or "INFO"

    @model_validator(mode="after")
    def validate_security_defaults(self) -> Settings:
        if os.getenv("VERCEL"):
            self.cookie_secure = True
            if self.upload_dir == str(BACKEND_ROOT / "storage" / "uploads"):
                self.upload_dir = "/tmp/veritas_uploads"
            if self.database_url.startswith("sqlite:///"):
                # Serverless root is read-only; fall back to /tmp only when no Postgres URL is set.
                self.database_url = "sqlite:////tmp/veritas.db"
        if self.app_env == "production":
            self.cookie_secure = True
            if len(self.jwt_secret.strip()) < 32:
                raise ValueError(
                    "JWT_SECRET must be set to at least 32 characters in production."
                )
        elif not self.jwt_secret.strip():
            # Generate an ephemeral secret so development/test sessions never use a known constant.
            self.jwt_secret = secrets.token_urlsafe(48)
            logger.warning(
                "JWT_SECRET is not set; generated an ephemeral secret for this process. "
                "Set JWT_SECRET in backend/.env for persistent sessions."
            )
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
