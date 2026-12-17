"""Integration tests for document upload, listing, chunks, and deletion."""

from __future__ import annotations

from io import BytesIO

from app.core.config import get_settings
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas


def _make_pdf(page_texts: list[str]) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    for text in page_texts:
        pdf.drawString(72, 720, text)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _upload(client: TestClient, filename: str, content: bytes, **data: str):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/octet-stream")},
        data=data,
    )


def test_upload_txt_then_list_and_fetch(client: TestClient) -> None:
    response = _upload(
        client,
        "policy_note.txt",
        b"Coverage: Collision\nDeductible: USD 500",
        doc_type="policy",
        policy_id="POL-1001",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ingested"
    assert body["chunk_count"] >= 1
    document_id = body["document_id"]

    listing = client.get("/api/v1/documents").json()
    assert listing["total"] == 1
    assert listing["documents"][0]["document_id"] == document_id
    assert listing["documents"][0]["chunk_count"] >= 1

    detail = client.get(f"/api/v1/documents/{document_id}").json()
    assert detail["page_count"] == 1
    assert detail["policy_id"] == "POL-1001"

    chunks = client.get(f"/api/v1/documents/{document_id}/chunks").json()
    assert chunks
    assert chunks[0]["document_id"] == document_id
    assert chunks[0]["page_number"] == 1


def test_pdf_pages_are_preserved(client: TestClient) -> None:
    data = _make_pdf(["PAGE ONE UNIQUE", "PAGE TWO UNIQUE"])
    response = _upload(client, "multi.pdf", data, doc_type="policy")
    assert response.status_code == 201
    document_id = response.json()["document_id"]

    chunks = client.get(f"/api/v1/documents/{document_id}/chunks").json()
    page_numbers = {chunk["page_number"] for chunk in chunks}
    assert page_numbers == {1, 2}


def test_duplicate_content_is_detected(client: TestClient) -> None:
    payload = b"identical content for dedup test"
    first = _upload(client, "a.txt", payload)
    assert first.json()["status"] == "ingested"

    second = _upload(client, "b.txt", payload)
    assert second.json()["status"] == "duplicate"
    assert second.json()["duplicate_of"] == first.json()["document_id"]

    assert client.get("/api/v1/documents").json()["total"] == 1


def test_unsupported_extension_rejected(client: TestClient) -> None:
    response = _upload(client, "bad.docx", b"data")
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_file_type"


def test_empty_file_rejected(client: TestClient) -> None:
    response = _upload(client, "empty.txt", b"")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_oversized_upload_rejected(client: TestClient, monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "max_upload_mb", 0, raising=False)
    response = _upload(client, "big.txt", b"x")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_scanned_pdf_yields_warning_not_silent_success(client: TestClient) -> None:
    data = _make_pdf([""])  # blank page -> no extractable text
    response = _upload(client, "scan.pdf", data)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "no_text"
    assert body["chunk_count"] == 0
    assert body["warnings"]


def test_delete_requires_confirmation_and_removes_data(client: TestClient) -> None:
    document_id = _upload(client, "delete_me.txt", b"some content to delete").json()["document_id"]

    unconfirmed = client.delete(f"/api/v1/documents/{document_id}")
    assert unconfirmed.status_code == 422

    confirmed = client.delete(f"/api/v1/documents/{document_id}", params={"confirm": "true"})
    assert confirmed.status_code == 200
    assert confirmed.json()["deleted"] is True
    assert confirmed.json()["chunks_deleted"] >= 1

    assert client.get(f"/api/v1/documents/{document_id}").status_code == 404
    assert client.get("/api/v1/documents").json()["total"] == 0


def test_get_missing_document_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/documents/DOC-DOES-NOT-EXIST")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
