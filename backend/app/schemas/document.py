"""Document and chunk schemas.

These Pydantic models are the contract for ingestion results and document
metadata. Page/chunk provenance is mandatory so every passage can be traced
back to its source.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# Allowed document types (kept intentionally small for v1).
DocumentType = Literal[
    "policy",
    "claim",
    "endorsement",
    "vehicle_record",
    "coverage_schedule",
    "correspondence",
    "other",
]

IngestionStatus = Literal["ingested", "duplicate", "no_text", "rejected"]


class Chunk(BaseModel):
    """A retrievable passage of a source document."""

    chunk_id: str
    document_id: str
    page_number: int | None = None
    chunk_index: int
    text: str
    source_name: str
    section_heading: str | None = None
    char_count: int = 0


class DocumentMetadata(BaseModel):
    """Stored metadata for an ingested document."""

    document_id: str
    doc_type: str
    filename: str
    source_name: str
    policy_id: str | None = None
    customer_id: str | None = None
    effective_date: str | None = None
    expiry_date: str | None = None
    page_count: int = 0
    source_path: str | None = None
    content_hash: str
    status: str = "ingested"
    warning: str | None = None
    ingested_at: datetime


class DocumentDetail(DocumentMetadata):
    """Document metadata plus convenience counts."""

    chunk_count: int = 0


class DocumentListResponse(BaseModel):
    """Paginated document listing."""

    total: int
    limit: int
    offset: int
    documents: list[DocumentDetail]


class IngestionResult(BaseModel):
    """Outcome of an ingestion attempt."""

    document_id: str
    filename: str
    status: IngestionStatus
    doc_type: str = "other"
    page_count: int = 0
    chunk_count: int = 0
    vector_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    content_hash: str = ""
    duplicate_of: str | None = None
    warnings: list[str] = Field(default_factory=list)


class DeleteResponse(BaseModel):
    """Result of deleting a document."""

    document_id: str
    deleted: bool
    chunks_deleted: int = 0
