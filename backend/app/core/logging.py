"""Structured logging configuration.

Logs are line-oriented and include a request ID when available. Secrets are
never logged; this module intentionally does not add any key material to log
records.
"""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar

from app.core.config import get_settings

# Correlation ID propagated across request handling and service calls.
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_CONFIGURED = False


class _RequestIdFilter(logging.Filter):
    """Inject the current request ID into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D102
        record.request_id = request_id_var.get()
        return True


class _KeyValueFormatter(logging.Formatter):
    """Minimal structured formatter: time, level, logger, request_id, message."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: D102
        record.request_id = getattr(record, "request_id", request_id_var.get())
        return (
            f"{self.formatTime(record, '%Y-%m-%dT%H:%M:%S%z')} "
            f"[{record.levelname}] "
            f"{record.name} "
            f"req={record.request_id} "
            f"{record.getMessage()}"
        )


def configure_logging() -> None:
    """Configure root logging once, based on settings.log_level."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_KeyValueFormatter())
    handler.addFilter(_RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Reduce noise from third-party HTTP libraries.
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(max(level, logging.WARNING))

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a module logger with the shared configuration applied."""
    configure_logging()
    return logging.getLogger(name)
