"""Integration tests for ingestion -> vector search and status counts."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _upload(client: TestClient, filename: str, content: bytes, **data: str):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/octet-stream")},
        data=data,
    )


def test_ingest_then_search_returns_provenance(client: TestClient) -> None:
    upload = _upload(
        client,
        "policy.txt",
        b"Policy POL-1001 collision deductible is 500 USD.",
        doc_type="policy",
        policy_id="POL-1001",
    )
    body = upload.json()
    assert body["vector_count"] >= 1
    document_id = body["document_id"]

    response = client.post(
        "/api/v1/search", json={"query": "POL-1001 collision deductible", "top_k": 3}
    )
    assert response.status_code == 200
    result = response.json()
    assert result["count"] >= 1
    assert result["embedding_provider"] == "hash"

    hit = result["hits"][0]
    assert hit["document_id"] == document_id
    assert hit["page_number"] == 1
    assert isinstance(hit["score"], float)


def test_search_on_empty_index_returns_no_hits(client: TestClient) -> None:
    response = client.post("/api/v1/search", json={"query": "anything at all", "top_k": 3})
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_status_reports_index_counts(client: TestClient) -> None:
    _upload(client, "a.txt", b"collision coverage and deductible", doc_type="policy")
    status = client.get("/api/v1/status").json()
    assert status["document_count"] == 1
    assert status["chunk_count"] >= 1
    assert status["vector_count"] >= 1
    assert status["providers"]["embedding_provider"] == "hash"


def test_delete_removes_vectors(client: TestClient) -> None:
    document_id = _upload(
        client, "delete_me.txt", b"content that will be vectorized", doc_type="policy"
    ).json()["document_id"]
    assert client.get("/api/v1/status").json()["vector_count"] >= 1

    client.delete(f"/api/v1/documents/{document_id}", params={"confirm": "true"})
    assert client.get("/api/v1/status").json()["vector_count"] == 0
