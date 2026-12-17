"""Tests for health and status endpoints."""

from __future__ import annotations

import json

from app import __version__
from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "PolicyGraph"
    assert body["version"] == __version__


def test_status_reports_providers_without_secrets(client: TestClient) -> None:
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    body = response.json()

    assert body["synthetic_data_only"] is True
    assert "providers" in body
    # No secret material must ever appear in the response.
    serialized = json.dumps(body).lower()
    assert "api_key" not in serialized
    assert "secret" not in serialized
    # With no provider configured, status must say so honestly.
    assert body["providers"]["llm_configured"] is False


def test_request_id_header_is_echoed(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "test-req-123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-req-123"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "not_found"
    assert "request_id" in body["error"]
