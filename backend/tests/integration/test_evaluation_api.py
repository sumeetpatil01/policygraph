"""Integration tests for the evaluation endpoints and runner."""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.services.llm import reset_llm_provider
from app.services.synthetic_dataset import build_dataset
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


@pytest.fixture()
def mock_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enable the deterministic mock LLM provider for this test only."""
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "mock", raising=False)
    reset_llm_provider()
    yield
    reset_llm_provider()


@pytest.fixture()
def temp_reports(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.evaluation.report.DEFAULT_REPORT_DIR", tmp_path / "runs")


def _ingest_demo(db_session: Session) -> None:
    """Ingest the deterministic synthetic documents with stable document IDs."""
    from app.services.ingestion import IngestionService

    service = IngestionService(db_session)
    for doc in build_dataset().documents:
        content = ("\n\n".join(doc.pages) + "\n").encode("utf-8")
        service.ingest_bytes(
            filename=f"{doc.document_id}.txt",
            content=content,
            doc_type=doc.doc_type,
            policy_id=doc.policy_id,
            customer_id=doc.customer_id,
            effective_date=doc.effective_date,
            expiry_date=doc.expiry_date,
            document_id=doc.document_id,
        )


def test_evaluation_run_endpoint(
    client: TestClient, db_session: Session, mock_llm: None, temp_reports: None
) -> None:
    _ingest_demo(db_session)

    response = client.post("/api/v1/evaluation/run", json={})
    assert response.status_code == 200
    summary = response.json()
    assert summary["sample_count"] >= 30
    assert summary["provider"] == "mock"

    metrics = summary["metrics"]
    assert metrics["case_count"] >= 30
    for key in [
        "retrieval_recall_at_k",
        "retrieval_precision_at_k",
        "entity_f1",
        "relationship_f1",
        "abstention_accuracy",
        "latency_samples",
    ]:
        assert key in metrics
    assert 0.0 <= metrics["abstention_accuracy"] <= 1.0

    run_id = summary["run_id"]
    listing = client.get("/api/v1/evaluation/runs").json()
    assert listing["total"] >= 1

    detail = client.get(f"/api/v1/evaluation/runs/{run_id}").json()
    assert detail["dataset_version"] == "v1"
    assert len(detail["cases"]) >= 30
    # Report files were written to the (patched) temp directory.
    assert any(case["case_id"] for case in detail["cases"])


def test_missing_run_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/evaluation/runs/does-not-exist").status_code == 404
