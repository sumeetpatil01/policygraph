"""Database repositories for documents and chunks."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import ChunkRow, DocumentRow
from app.schemas.document import Chunk, DocumentDetail, DocumentMetadata


class DocumentRepository:
    """Persistence operations for documents and their chunks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #
    def get(self, document_id: str) -> DocumentRow | None:
        stmt = select(DocumentRow).where(DocumentRow.document_id == document_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_hash(self, content_hash: str) -> DocumentRow | None:
        stmt = select(DocumentRow).where(DocumentRow.content_hash == content_hash)
        return self.db.execute(stmt).scalars().first()

    def exists(self, document_id: str) -> bool:
        return self.get(document_id) is not None

    def count_documents(self) -> int:
        return int(self.db.execute(select(func.count(DocumentRow.id))).scalar_one())

    def count_chunks(self, document_id: str | None = None) -> int:
        stmt = select(func.count(ChunkRow.id))
        if document_id is not None:
            stmt = stmt.where(ChunkRow.document_id == document_id)
        return int(self.db.execute(stmt).scalar_one())

    def list_documents(self, limit: int = 50, offset: int = 0) -> list[DocumentRow]:
        stmt = (
            select(DocumentRow)
            .order_by(DocumentRow.ingested_at.desc(), DocumentRow.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.execute(stmt).scalars().all())

    def list_chunks(self, document_id: str) -> list[ChunkRow]:
        stmt = (
            select(ChunkRow)
            .where(ChunkRow.document_id == document_id)
            .order_by(ChunkRow.chunk_index)
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_chunk(self, chunk_id: str) -> ChunkRow | None:
        stmt = select(ChunkRow).where(ChunkRow.chunk_id == chunk_id)
        return self.db.execute(stmt).scalar_one_or_none()

    # ------------------------------------------------------------------ #
    # Mutations
    # ------------------------------------------------------------------ #
    def add_document(
        self,
        *,
        document_id: str,
        doc_type: str,
        filename: str,
        source_name: str,
        content_hash: str,
        page_count: int,
        source_path: str | None = None,
        policy_id: str | None = None,
        customer_id: str | None = None,
        effective_date: str | None = None,
        expiry_date: str | None = None,
        status: str = "ingested",
        warning: str | None = None,
    ) -> DocumentRow:
        row = DocumentRow(
            document_id=document_id,
            doc_type=doc_type,
            filename=filename,
            source_name=source_name,
            content_hash=content_hash,
            page_count=page_count,
            source_path=source_path,
            policy_id=policy_id,
            customer_id=customer_id,
            effective_date=effective_date,
            expiry_date=expiry_date,
            status=status,
            warning=warning,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def add_chunks(self, document_id: str, source_name: str, chunks: list[Chunk]) -> int:
        for chunk in chunks:
            self.db.add(
                ChunkRow(
                    chunk_id=chunk.chunk_id,
                    document_id=document_id,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    source_name=source_name,
                    section_heading=chunk.section_heading,
                    char_count=chunk.char_count or len(chunk.text),
                )
            )
        self.db.flush()
        return len(chunks)

    def delete(self, document_id: str) -> tuple[bool, int]:
        """Delete a document and its chunks. Returns (deleted, chunks_deleted)."""
        row = self.get(document_id)
        if row is None:
            return False, 0
        chunk_count = self.count_chunks(document_id)
        self.db.execute(delete(ChunkRow).where(ChunkRow.document_id == document_id))
        self.db.execute(delete(DocumentRow).where(DocumentRow.document_id == document_id))
        self.db.flush()
        return True, chunk_count

    # ------------------------------------------------------------------ #
    # Serialization helpers
    # ------------------------------------------------------------------ #
    def to_metadata(self, row: DocumentRow) -> DocumentMetadata:
        return DocumentMetadata(
            document_id=row.document_id,
            doc_type=row.doc_type,
            filename=row.filename,
            source_name=row.source_name,
            policy_id=row.policy_id,
            customer_id=row.customer_id,
            effective_date=row.effective_date,
            expiry_date=row.expiry_date,
            page_count=row.page_count,
            source_path=row.source_path,
            content_hash=row.content_hash,
            status=row.status,
            warning=row.warning,
            ingested_at=row.ingested_at,
        )

    def to_detail(self, row: DocumentRow) -> DocumentDetail:
        return DocumentDetail(
            **self.to_metadata(row).model_dump(),
            chunk_count=self.count_chunks(row.document_id),
        )
