"""Security-focused tests: no path/secret leakage and sanitized errors."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient


def _upload(client: TestClient, filename: str, content: bytes, **data: str):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/octet-stream")},
        data=data,
    )


def test_document_responses_do_not_leak_filesystem_paths(client: TestClient) -> None:
    _upload(client, "a.txt", b"collision coverage text", doc_type="policy")
    listing = client.get("/api/v1/documents").json()
    serialized = json.dumps(listing).lower()
    assert "source_path" not in serialized
    assert "d:\\" not in serialized
    assert "c:\\" not in serialized
    assert "/home/" not in serialized


def test_error_envelope_is_sanitized(client: TestClient) -> None:
    response = client.get("/api/v1/documents/does-not-exist")
    assert response.status_code == 404
    body = json.dumps(response.json()).lower()
    assert "traceback" not in body
    assert "source_path" not in body
    assert response.json()["error"]["request_id"]


def test_status_never_exposes_secrets(client: TestClient) -> None:
    body = json.dumps(client.get("/api/v1/status").json()).lower()
    for token in ["api_key", "secret", "password"]:
        assert token not in body


def test_oversized_upload_rejected(client: TestClient, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_mb", 0, raising=False)
    assert _upload(client, "big.txt", b"x").status_code == 413


def test_unsupported_type_rejected(client: TestClient) -> None:
    assert _upload(client, "malware.exe", b"MZ").status_code == 415


def test_graph_missing_entity_returns_clean_404(client: TestClient) -> None:
    response = client.get("/api/v1/graph/entities/POL-9999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
