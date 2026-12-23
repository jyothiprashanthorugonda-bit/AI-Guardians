"""End-to-end API tests for analyze, report polling, history routing, dashboard stats, and failures."""

from __future__ import annotations

import io
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine

from app.core.config import Settings
from app.db.session import create_session_factory
from app.modules.claims.service import ClaimsExtractionResponseSchema, StructuredClaimSchema
from app.modules.evidence.service import StanceClassificationSchema
from app.modules.orchestrator.service import execute_verification_pipeline
from app.providers.errors import ProviderError


def _register_and_login(client: TestClient, email: str) -> None:
    assert (
        client.post(
            "/api/auth/register",
            json={"name": "Tester", "email": email, "password": "strong-password-1"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": email, "password": "strong-password-1"},
        ).status_code
        == 200
    )


def _upload_png(client: TestClient) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), (10, 20, 30)).save(buf, format="PNG")
    resp = client.post(
        "/api/verify/upload",
        files={"file": ("sample.png", buf.getvalue(), "image/png")},
    )
    assert resp.status_code == 201
    return resp.json()["image_id"]


def test_history_route_not_shadowed_by_report_uuid(client: TestClient) -> None:
    _register_and_login(client, "hist@example.com")
    resp = client.get("/api/verify/history")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"items", "total", "page", "page_size"}
    assert body["total"] == 0


def test_analyze_development_mode_and_dashboard_stats(client: TestClient) -> None:
    _register_and_login(client, "dev@example.com")
    image_id = _upload_png(client)

    start = client.post(
        "/api/verify/analyze",
        json={
            "image_id": image_id,
            "caption": "Bridge flooded heavily in London yesterday morning.",
            "timezone": "UTC",
        },
    )
    assert start.status_code == 202
    report_id = start.json()["report_id"]

    report_resp = client.get(f"/api/verify/{report_id}")
    assert report_resp.status_code == 200
    report = report_resp.json()
    assert report["status"] == "COMPLETED"
    assert report["mode"] == "DEVELOPMENT"
    assert report["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert report["confidence"] is None
    assert len(report["limitations"]) > 0

    # History search, filter, and dashboard stats
    hist = client.get("/api/verify/history?q=Bridge&verdict=INSUFFICIENT_EVIDENCE")
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    stats = client.get("/api/dashboard/stats")
    assert stats.status_code == 200
    assert stats.json()["total"] == 1
    assert stats.json()["by_verdict"]["INSUFFICIENT_EVIDENCE"] == 1
    assert len(stats.json()["daily_counts"]) == 14


def test_analyze_rejects_ssrf_source_url_and_other_user_image(client: TestClient) -> None:
    _register_and_login(client, "a@example.com")
    image_id = _upload_png(client)

    ssrf = client.post(
        "/api/verify/analyze",
        json={
            "image_id": image_id,
            "caption": "Valid caption for SSRF rejection test.",
            "source_url": "http://127.0.0.1:8000/api/health",
            "timezone": "UTC",
        },
    )
    assert ssrf.status_code == 400
    assert ssrf.json()["error"]["code"] == "UNSAFE_SOURCE_URL"

    client.post("/api/auth/logout")
    _register_and_login(client, "b@example.com")
    other = client.post(
        "/api/verify/analyze",
        json={
            "image_id": image_id,
            "caption": "Trying to access another user's image.",
            "timezone": "UTC",
        },
    )
    assert other.status_code == 404


def test_delete_report_and_cross_user_isolation(client: TestClient) -> None:
    _register_and_login(client, "owner2@example.com")
    image_id = _upload_png(client)
    report_id = client.post(
        "/api/verify/analyze",
        json={
            "image_id": image_id,
            "caption": "Report scheduled for ownership and deletion test.",
            "timezone": "UTC",
        },
    ).json()["report_id"]

    client.post("/api/auth/logout")
    _register_and_login(client, "other2@example.com")
    assert client.get(f"/api/verify/{report_id}").status_code == 404
    assert client.delete(f"/api/verify/{report_id}").status_code == 404

    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={"email": "owner2@example.com", "password": "strong-password-1"},
    )
    assert client.delete(f"/api/verify/{report_id}").status_code == 204
    assert client.get(f"/api/verify/{report_id}").status_code == 404


class _FakeLLM:
    def generate_json(self, *, system_instruction: str, user_content: str, response_model: Any):
        if response_model is ClaimsExtractionResponseSchema:
            return ClaimsExtractionResponseSchema(
                claims=[
                    StructuredClaimSchema(
                        text="Historic bridge collapsed today",
                        event="Historic bridge collapse",
                        location="London",
                        date_text="today",
                        entities=["London"],
                    )
                ]
            )
        return StanceClassificationSchema(stance="NEUTRAL", quoted_passage="")


class _FailingSearch:
    def search(self, query: str, *, max_results: int = 5):
        raise ProviderError("tavily", "provider down")


def test_pipeline_with_fakes_handles_provider_down_gracefully(
    client: TestClient, db_engine: Engine, test_settings: Settings
) -> None:
    _register_and_login(client, "pipe@example.com")
    image_id = _upload_png(client)

    from app.db.models import User, VerificationReport

    sf = create_session_factory(db_engine)
    with sf() as db:
        user = db.query(User).filter_by(email="pipe@example.com").one()
        report = VerificationReport(
            user_id=user.id,
            image_id=image_id,
            caption="Historic bridge collapsed today in London.",
            timezone="UTC",
            status="PENDING",
        )
        db.add(report)
        db.commit()
        report_id = report.id

    execute_verification_pipeline(
        report_id=report_id,
        session_factory=sf,
        settings=test_settings,
        llm_provider=_FakeLLM(),
        search_provider=_FailingSearch(),
        use_configured_providers=False,
    )

    resp = client.get(f"/api/verify/{report_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "COMPLETED"
    assert body["mode"] == "LIVE"
    assert body["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert body["confidence"] is None
    assert any("provider down" in lim for lim in body["limitations"])
