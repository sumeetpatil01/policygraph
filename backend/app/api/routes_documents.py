"""Document endpoints: upload, list, detail, chunks, delete."""

from __future__ import annotations

import contextlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.db.graph_repository import GraphRepository
from app.db.repositories import DocumentRepository
from app.db.session import get_db
from app.schemas.document import (
    Chunk,
    DeleteResponse,
    DocumentDetail,
    DocumentListResponse,
    IngestionResult,
)
from app.services.ingestion import IngestionService
from app.services.vector_store import delete_document_vectors

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=IngestionResult, status_code=201)
async def upload_document(
    file: UploadFile = File(..., description="A synthetic PDF or TXT document."),
    doc_type: str = Form("other"),
    policy_id: str | None = Form(None),
    customer_id: str | None = Form(None),
    effective_date: str | None = Form(None),
    expiry_date: str | None = Form(None),
    db: Session = Depends(get_db),
) -> IngestionResult:
    """Ingest a single uploaded document (one file per request)."""
    content = await file.read()
    service = IngestionService(db)
    return service.ingest_bytes(
        filename=file.filename or "upload",
        content=content,
        doc_type=doc_type,
        policy_id=policy_id,
        customer_id=customer_id,
        effective_date=effective_date,
        expiry_date=expiry_date,
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    """List ingested documents (most recent first)."""
    repo = DocumentRepository(db)
    total = repo.count_documents()
    documents = [repo.to_detail(row) for row in repo.list_documents(limit=limit, offset=offset)]
    return DocumentListResponse(total=total, limit=limit, offset=offset, documents=documents)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str, db: Session = Depends(get_db)) -> DocumentDetail:
    """Return metadata for one document."""
    repo = DocumentRepository(db)
    row = repo.get(document_id)
    if row is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")
    return repo.to_detail(row)


@router.get("/{document_id}/chunks", response_model=list[Chunk])
def get_document_chunks(document_id: str, db: Session = Depends(get_db)) -> list[Chunk]:
    """Return the stored chunks for a document, in order, with provenance."""
    repo = DocumentRepository(db)
    if repo.get(document_id) is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")
    return [
        Chunk(
            chunk_id=row.chunk_id,
            document_id=row.document_id,
            page_number=row.page_number,
            chunk_index=row.chunk_index,
            text=row.text,
            source_name=row.source_name,
            section_heading=row.section_heading,
            char_count=row.char_count,
        )
        for row in repo.list_chunks(document_id)
    ]


@router.delete("/{document_id}", response_model=DeleteResponse)
def delete_document(
    document_id: str,
    confirm: bool = Query(False, description="Must be true to confirm deletion."),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    """Delete a document, its chunks, and its stored file (requires confirm)."""
    if not confirm:
        raise ValidationError("Deletion requires confirm=true.")
    repo = DocumentRepository(db)
    row = repo.get(document_id)
    if row is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")

    source_path = row.source_path
    deleted, chunks_deleted = repo.delete(document_id)
    GraphRepository(db).delete_for_document(document_id)
    db.commit()

    if source_path:
        with contextlib.suppress(OSError):
            Path(source_path).unlink(missing_ok=True)

    delete_document_vectors(document_id)

    return DeleteResponse(document_id=document_id, deleted=deleted, chunks_deleted=chunks_deleted)
