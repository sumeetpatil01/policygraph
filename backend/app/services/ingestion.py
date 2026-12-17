"""Document ingestion: validate, extract, chunk, persist, deduplicate."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import (
    PayloadTooLargeError,
    ProviderNotConfiguredError,
    UnsupportedFileTypeError,
    ValidationError,
)
from app.core.logging import get_logger
from app.db.graph_repository import GraphRepository
from app.db.repositories import DocumentRepository
from app.schemas.document import Chunk, IngestionResult
from app.services import pdf_extractor
from app.services.chunking import chunk_pages
from app.services.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.entity_extraction import extract_from_document
from app.services.vector_store import (
    VectorStore,
    build_chunk_metadata,
    get_vector_store,
)

logger = get_logger(__name__)


def compute_content_hash(content: bytes) -> str:
    """Return the SHA-256 hex digest of ``content``."""
    return hashlib.sha256(content).hexdigest()


def _extension(filename: str) -> str:
    return Path(filename).suffix.lower()


class IngestionService:
    """Orchestrates ingestion of a single document from raw bytes."""

    def __init__(
        self,
        db: Session,
        *,
        vector_store: VectorStore | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.db = db
        self.repo = DocumentRepository(db)
        self.settings = get_settings()
        self._vector_store = vector_store
        self._embedder = embedder

    @property
    def vector_store(self) -> VectorStore:
        if self._vector_store is None:
            self._vector_store = get_vector_store()
        return self._vector_store

    @property
    def embedder(self) -> EmbeddingProvider:
        if self._embedder is None:
            self._embedder = get_embedding_provider()
        return self._embedder

    def ingest_bytes(
        self,
        *,
        filename: str,
        content: bytes,
        doc_type: str = "other",
        policy_id: str | None = None,
        customer_id: str | None = None,
        effective_date: str | None = None,
        expiry_date: str | None = None,
        document_id: str | None = None,
    ) -> IngestionResult:
        """Ingest raw bytes and return the outcome. Raises on invalid input."""
        if not filename or not filename.strip():
            raise ValidationError("A filename is required.")

        extension = _extension(filename)
        if extension not in pdf_extractor.SUPPORTED_EXTENSIONS:
            allowed = ", ".join(sorted(e.lstrip('.') for e in pdf_extractor.SUPPORTED_EXTENSIONS))
            raise UnsupportedFileTypeError(
                f"Unsupported file type '{extension or '(none)'}'. Allowed types: {allowed}."
            )

        if len(content) == 0:
            raise ValidationError("The uploaded file is empty.")
        if len(content) > self.settings.max_upload_bytes:
            raise PayloadTooLargeError(
                f"File exceeds the {self.settings.max_upload_mb} MB limit."
            )

        content_hash = compute_content_hash(content)
        existing = self.repo.get_by_hash(content_hash)
        if existing is not None:
            return IngestionResult(
                document_id=existing.document_id,
                filename=filename,
                status="duplicate",
                doc_type=existing.doc_type,
                page_count=existing.page_count,
                chunk_count=self.repo.count_chunks(existing.document_id),
                content_hash=content_hash,
                duplicate_of=existing.document_id,
                warnings=["Identical content was already ingested; duplicate ignored."],
            )

        doc_id = document_id or self._new_document_id()
        if self.repo.exists(doc_id):
            raise ValidationError(f"document_id '{doc_id}' already exists.")

        try:
            extraction = pdf_extractor.extract_text(filename, content)
        except Exception as exc:  # noqa: BLE001 - convert to a clean client error
            logger.warning("extraction failed filename=%s error=%s", filename, type(exc).__name__)
            raise ValidationError("Could not parse the uploaded document.") from exc

        warnings = list(extraction.warnings)
        status: str = "ingested"
        chunks: list[Chunk] = []

        if extraction.is_empty:
            status = "no_text"
            warnings.append("Document stored without searchable text.")
        else:
            text_chunks = chunk_pages(
                [(page.page_number, page.text) for page in extraction.pages]
            )
            chunks = [
                Chunk(
                    chunk_id=f"{doc_id}-C{chunk.chunk_index:04d}",
                    document_id=doc_id,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    source_name=filename,
                    section_heading=chunk.section_heading,
                    char_count=len(chunk.text),
                )
                for chunk in text_chunks
            ]

        stored_path = self._store_file(doc_id, extension, content)

        doc_row = self.repo.add_document(
            document_id=doc_id,
            doc_type=doc_type,
            filename=filename,
            source_name=filename,
            content_hash=content_hash,
            page_count=extraction.page_count,
            source_path=str(stored_path),
            policy_id=policy_id,
            customer_id=customer_id,
            effective_date=effective_date,
            expiry_date=expiry_date,
            status=status,
            warning="; ".join(warnings) if warnings else None,
        )
        if chunks:
            self.repo.add_chunks(doc_id, filename, chunks)
        self.db.commit()

        vector_count = 0
        if chunks:
            vector_count, vector_warnings = self._index_chunks(
                document_id=doc_id,
                chunks=chunks,
                doc_type=doc_type,
                policy_id=policy_id,
                customer_id=customer_id,
                effective_date=effective_date,
                expiry_date=expiry_date,
                source_name=filename,
            )
            warnings.extend(vector_warnings)

        entity_count = 0
        relationship_count = 0
        if chunks:
            outcome = extract_from_document(self.repo.to_metadata(doc_row), chunks)
            graph_repo = GraphRepository(self.db)
            entity_count = graph_repo.add_entities(outcome.entities)
            relationship_count = graph_repo.add_relationships(outcome.relationships)
            self.db.commit()

        logger.info(
            "ingested document_id=%s status=%s pages=%d chunks=%d vectors=%d "
            "entities=%d relationships=%d",
            doc_id,
            status,
            extraction.page_count,
            len(chunks),
            vector_count,
            entity_count,
            relationship_count,
        )
        return IngestionResult(
            document_id=doc_id,
            filename=filename,
            status=status,
            doc_type=doc_type,
            page_count=extraction.page_count,
            chunk_count=len(chunks),
            vector_count=vector_count,
            entity_count=entity_count,
            relationship_count=relationship_count,
            content_hash=content_hash,
            warnings=warnings,
        )

    def _index_chunks(
        self,
        *,
        document_id: str,
        chunks: list[Chunk],
        doc_type: str,
        policy_id: str | None,
        customer_id: str | None,
        effective_date: str | None,
        expiry_date: str | None,
        source_name: str,
    ) -> tuple[int, list[str]]:
        """Embed and upsert chunks into the vector store (best-effort)."""
        try:
            vectors = self.embedder.embed_texts([chunk.text for chunk in chunks])
            metadatas = [
                build_chunk_metadata(
                    document_id=document_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    source_name=source_name,
                    doc_type=doc_type,
                    policy_id=policy_id,
                    customer_id=customer_id,
                    effective_date=effective_date,
                    expiry_date=expiry_date,
                )
                for chunk in chunks
            ]
            written = self.vector_store.add(
                ids=[chunk.chunk_id for chunk in chunks],
                embeddings=vectors,
                documents=[chunk.text for chunk in chunks],
                metadatas=metadatas,
            )
            return written, []
        except ProviderNotConfiguredError as exc:
            logger.warning("vector indexing skipped document_id=%s", document_id)
            return 0, [f"Vector indexing skipped: {exc.message}"]
        except Exception as exc:  # noqa: BLE001 - indexing must not fail ingestion
            logger.warning(
                "vector indexing failed document_id=%s error=%s", document_id, type(exc).__name__
            )
            return 0, ["Vector indexing failed; chunks were stored without vectors."]

    def _new_document_id(self) -> str:
        return "DOC-" + uuid.uuid4().hex[:12].upper()

    def _store_file(self, doc_id: str, extension: str, content: bytes) -> Path:
        self.settings.ensure_directories()
        target = self.settings.upload_path / f"{doc_id}{extension}"
        target.write_bytes(content)
        return target
