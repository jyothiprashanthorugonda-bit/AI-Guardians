"""Tests for CSRF Origin enforcement, rate limiting, FK cascades, and stale job recovery."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import rate_limiter
from app.db.models import AnalysisHistory, UploadedImage, User, VerificationReport
from app.db.session import create_session_factory
from app.main import create_app, mark_stale_jobs_failed


def test_disallowed_origin_is_blocked_on_state_changing_requests(
    client: TestClient,
) -> None:
    resp = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "password123"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN_ORIGIN"


def test_allowed_origin_passes_csrf_check(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/register",
        json={
            "name": "Grace Hopper",
            "email": "grace@example.com",
            "password": "secure-password-1",
        },
        headers={"Origin": "http://localhost:5173"},
    )
    assert resp.status_code == 201


def test_security_headers_are_attached(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_auth_rate_limiter_enforces_limit(tmp_path: Path, db_engine: Engine) -> None:
    strict_settings = Settings(
        app_env="test",
        database_url=str(db_engine.url),
        jwt_secret="test-only-jwt-secret-key-at-least-32-characters-long",
        upload_dir=str(tmp_path / "uploads"),
        rate_limit_auth_requests=2,
        rate_limit_auth_window_seconds=60,
    )
    rate_limiter.reset()
    app = create_app(settings_override=strict_settings)
    SessionFactory = create_session_factory(db_engine)

    def override_get_db():
        db = SessionFactory()
        try:
            yield db
        finally:
            db.close()

    from app.db.session import get_db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as limited_client:
        assert (
            limited_client.post(
                "/api/auth/login",
                json={"email": "x@example.com", "password": "pw"},
            ).status_code
            != 429
        )
        assert (
            limited_client.post(
                "/api/auth/login",
                json={"email": "x@example.com", "password": "pw"},
            ).status_code
            != 429
        )
        third = limited_client.post(
            "/api/auth/login",
            json={"email": "x@example.com", "password": "pw"},
        )
        assert third.status_code == 429
        assert third.json()["error"]["code"] == "RATE_LIMITED"
    rate_limiter.reset()


def test_sqlite_foreign_key_cascade_and_stale_job_recovery(
    db_engine: Engine, db_session: Session
) -> None:
    user = User(name="Test", email="fk@example.com", password_hash="hashed")
    db_session.add(user)
    db_session.flush()

    image = UploadedImage(
        user_id=user.id,
        storage_key="fk-test.png",
        original_filename="fk.png",
        content_type="image/png",
        format="PNG",
        width=10,
        height=10,
        size_bytes=123,
        exif_json={},
    )
    db_session.add(image)
    db_session.flush()

    pending = VerificationReport(
        user_id=user.id,
        image_id=image.id,
        caption="Pending verification caption",
        timezone="UTC",
        status="PENDING",
    )
    processing = VerificationReport(
        user_id=user.id,
        image_id=image.id,
        caption="Processing verification caption",
        timezone="UTC",
        status="PROCESSING",
        stage="claims",
    )
    completed = VerificationReport(
        user_id=user.id,
        image_id=image.id,
        caption="Completed verification caption",
        timezone="UTC",
        status="COMPLETED",
        verdict="INSUFFICIENT_EVIDENCE",
    )
    db_session.add_all([pending, processing, completed])
    db_session.flush()

    db_session.add(
        AnalysisHistory(report_id=pending.id, stage="metadata", event="started", detail="")
    )
    db_session.commit()

    changed = mark_stale_jobs_failed(db_session)
    assert changed == 2

    db_session.expire_all()
    assert db_session.get(VerificationReport, pending.id).status == "FAILED"
    assert db_session.get(VerificationReport, processing.id).status == "FAILED"
    assert db_session.get(VerificationReport, completed.id).status == "COMPLETED"

    # Deleting user must cascade delete images, reports, and history in SQLite.
    db_session.delete(user)
    db_session.commit()

    with create_session_factory(db_engine)() as verify_session:
        assert verify_session.scalars(select(UploadedImage)).all() == []
        assert verify_session.scalars(select(VerificationReport)).all() == []
        assert verify_session.scalars(select(AnalysisHistory)).all() == []


def test_production_requires_strong_jwt_secret_and_forces_secure_cookie() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env="production", jwt_secret="too-short")

    prod = Settings(
        app_env="production",
        jwt_secret="a" * 40,
        cookie_secure=False,
    )
    assert prod.cookie_secure is True
