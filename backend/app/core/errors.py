"""Consistent, sanitized error handling for the API.

Client-facing errors always use a stable JSON envelope and never expose stack
traces, filesystem paths, or secrets.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, request_id_var

logger = get_logger(__name__)


class PolicyGraphError(Exception):
    """Base class for application errors that map to a clean API response."""

    status_code: int = 400
    code: str = "policygraph_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class NotFoundError(PolicyGraphError):
    """Requested resource does not exist."""

    status_code = 404
    code = "not_found"


class ValidationError(PolicyGraphError):
    """Caller supplied invalid or unsupported input."""

    status_code = 422
    code = "validation_error"


class UnsupportedFileTypeError(PolicyGraphError):
    """Uploaded file type is not supported."""

    status_code = 415
    code = "unsupported_file_type"


class PayloadTooLargeError(PolicyGraphError):
    """Uploaded payload exceeds the configured limit."""

    status_code = 413
    code = "payload_too_large"


class ProviderNotConfiguredError(PolicyGraphError):
    """A required model/provider is not configured."""

    status_code = 503
    code = "provider_not_configured"


class ProviderError(PolicyGraphError):
    """A model/provider call failed or timed out at runtime."""

    status_code = 502
    code = "provider_error"


def _error_body(code: str, message: str) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id_var.get(),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers that return sanitized error envelopes."""

    @app.exception_handler(PolicyGraphError)
    async def _handle_app_error(_: Request, exc: PolicyGraphError) -> JSONResponse:
        logger.warning("application error code=%s message=%s", exc.code, exc.message)
        return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_body("validation_error", "Request validation failed.")
            | {"details": exc.errors()},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return JSONResponse(status_code=exc.status_code, content=_error_body(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Log the detail server-side, but never leak it to the client.
        logger.exception("unhandled error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "An unexpected internal error occurred."),
        )
