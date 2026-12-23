"""Shared pytest fixtures for VeritasAI backend tests."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import rate_limiter
from app.db.base import Base
from app.db.session import create_db_engine, create_session_factory, get_db
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "test_veritas.db"
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret="test-only-jwt-secret-key-at-least-32-characters-long",
        allowed_origins="http://localhost:5173,http://127.0.0.1:5173",
        upload_dir=str(upload_dir),
        rate_limit_auth_requests=100,
        rate_limit_auth_window_seconds=60,
        llm_provider="gemini",
        llm_api_key="",
        openai_api_key="",
        search_provider="tavily",
        search_api_key="",
        google_cse_id="",
        reverse_image_provider="",
        google_cloud_vision_api_key="",
    )


@pytest.fixture()
def db_engine(test_settings: Settings) -> Generator[Engine, None, None]:
    engine = create_db_engine(test_settings.database_url)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    SessionFactory = create_session_factory(db_engine)
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(
    test_settings: Settings, db_engine: Engine
) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    SessionFactory = create_session_factory(db_engine)
    app = create_app(settings_override=test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    rate_limiter.reset()
