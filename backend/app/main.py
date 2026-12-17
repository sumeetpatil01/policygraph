"""FastAPI application factory and ASGI entrypoint."""

from __future__ import annotations

import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import (
    routes_documents,
    routes_evaluation,
    routes_graph,
    routes_health,
    routes_query,
    routes_search,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_var
from app.db.session import init_db

logger = get_logger(__name__)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging()
    settings = get_settings()
    settings.ensure_directories()
    init_db()

    app = FastAPI(
        title="PolicyGraph API",
        description=(
            "Document intelligence and knowledge-graph API over SYNTHETIC "
            "insurance documents. Research/portfolio prototype only — not for "
            "real insurance decisions."
        ),
        version=__version__,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        """Attach a correlation ID to every request and its log records."""
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)

    app.include_router(routes_health.router, prefix="/api/v1")
    app.include_router(routes_documents.router, prefix="/api/v1")
    app.include_router(routes_search.router, prefix="/api/v1")
    app.include_router(routes_graph.router, prefix="/api/v1")
    app.include_router(routes_query.router, prefix="/api/v1")
    app.include_router(routes_evaluation.router, prefix="/api/v1")

    logger.info("PolicyGraph app created (env=%s, version=%s)", settings.environment, __version__)
    return app


app = create_app()
