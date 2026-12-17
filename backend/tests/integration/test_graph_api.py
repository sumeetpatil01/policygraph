"""Integration tests for graph endpoints after ingestion."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _upload(client: TestClient, filename: str, content: bytes, **data: str):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/octet-stream")},
        data=data,
    )


def _ingest_claim(client: TestClient):
    text = (
        b"CLAIM FORM - CLM-2001\nPolicy: POL-1001\nCustomer: CUST-0001\n"
        b"Vehicle: VEH-3001\nNamed insured: Ava Thompson (CUST-0001)\n"
        b"Insurer: Fictitious Mutual (SYNTHETIC)"
    )
    return _upload(
        client, "claim.txt", text, doc_type="claim", policy_id="POL-1001", customer_id="CUST-0001"
    )


def test_ingest_builds_graph_and_status_counts(client: TestClient) -> None:
    body = _ingest_claim(client).json()
    assert body["entity_count"] >= 3
    assert body["relationship_count"] >= 1

    status = client.get("/api/v1/status").json()
    assert status["entity_count"] >= 3
    assert status["relationship_count"] >= 1


def test_graph_entity_lookup(client: TestClient) -> None:
    _ingest_claim(client)
    response = client.get("/api/v1/graph/entities/POL-1001")
    assert response.status_code == 200
    data = response.json()
    assert data["entity"]["entity_id"] == "POL-1001"
    assert data["edges"]


def test_graph_search_by_name(client: TestClient) -> None:
    _ingest_claim(client)
    data = client.get("/api/v1/graph/search", params={"q": "Ava"}).json()
    assert data["count"] >= 1
    assert any(entity["entity_id"] == "CUST-0001" for entity in data["entities"])


def test_graph_neighbors_are_bounded(client: TestClient) -> None:
    _ingest_claim(client)
    data = client.get("/api/v1/graph/neighbors/CUST-0001", params={"hops": 1}).json()
    ids = {node["entity_id"] for node in data["nodes"]}
    assert "POL-1001" in ids
    assert "CLM-2001" not in ids


def test_graph_export(client: TestClient) -> None:
    _ingest_claim(client)
    data = client.get("/api/v1/graph/export").json()
    assert data["node_count"] >= 3
    assert data["edge_count"] >= 1


def test_missing_entity_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/graph/entities/POL-9999").status_code == 404


def test_delete_removes_graph_rows(client: TestClient) -> None:
    document_id = _ingest_claim(client).json()["document_id"]
    assert client.get("/api/v1/status").json()["entity_count"] >= 3

    client.delete(f"/api/v1/documents/{document_id}", params={"confirm": "true"})
    assert client.get("/api/v1/status").json()["entity_count"] == 0
    assert client.get("/api/v1/status").json()["relationship_count"] == 0
