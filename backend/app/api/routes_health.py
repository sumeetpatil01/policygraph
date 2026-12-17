"""Health and system-status endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings
from app.schemas.system import HealthResponse, ProviderStatus, StatusResponse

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
def status() -> StatusResponse:
    """Return configured services and aggregate counts.

    Counts are placeholders (0) until the persistence and retrieval layers are
    wired up in later phases. No secret value is ever included.
    """
    settings = get_settings()
    provider_info = settings.provider_status()
    return StatusResponse(
        status="ok",
        version=__version__,
        environment=settings.environment,
        providers=ProviderStatus(**provider_info),
    )
