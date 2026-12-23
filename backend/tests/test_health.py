"""Tests for GET /api/health."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_db_ok_and_unconfigured_providers(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert set(body["providers"].keys()) == {"llm", "search", "reverse_image"}
    assert body["providers"]["llm"] == "not_configured"
    assert body["providers"]["search"] == "not_configured"
    assert body["providers"]["reverse_image"] == "not_configured"
