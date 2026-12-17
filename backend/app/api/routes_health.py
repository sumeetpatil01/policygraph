"""Health and system-status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.db.graph_repository import GraphRepository
from app.db.repositories import DocumentRepository
from app.db.session import get_db
from app.schemas.system import HealthResponse, ProviderStatus, StatusResponse
from app.services.embeddings import effective_provider_name
from app.services.vector_store import get_vector_store

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Basic health check")
def health() -> HealthResponse:
    """Return a lightweight liveness response."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=__version__,
        environment=settings.environment,
    )


@router.get("/status", response_model=StatusResponse, summary="System status")
def status(db: Session = Depends(get_db)) -> StatusResponse:
    """Return configured services and aggregate counts (no secrets)."""
    settings = get_settings()
    repo = DocumentRepository(db)

    provider_info = settings.provider_status()
    provider_info["embedding_provider"] = effective_provider_name()

    try:
        vector_count = get_vector_store().count()
    except Exception:  # noqa: BLE001 - status must not fail if vectors are unavailable
        vector_count = 0

    graph_repo = GraphRepository(db)

    return StatusResponse(
        status="ok",
        version=__version__,
        environment=settings.environment,
        document_count=repo.count_documents(),
        chunk_count=repo.count_chunks(),
        vector_count=vector_count,
        entity_count=graph_repo.count_entities(),
        relationship_count=graph_repo.count_relationships(),
        providers=ProviderStatus(**provider_info),
    )
