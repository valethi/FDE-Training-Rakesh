"""Structured JSON logging with a per-call trace ID (NFR-013) and PII masking (NFR-008)."""

from __future__ import annotations

import contextvars
import json
import logging
import sys
import uuid
from datetime import UTC, datetime

from claims_triage_mcp.security.masking import MaskingLogFilter

_trace_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("trace_id", default=None)

LOGGER_NAME = "claims_triage_mcp"


def new_trace_id(seed: str | None = None) -> str:
    tid = seed if seed and len(seed) <= 64 else f"tr-{uuid.uuid4().hex[:16]}"
    _trace_id.set(tid)
    return tid


def current_trace_id() -> str:
    tid = _trace_id.get()
    return tid if tid else new_trace_id()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "trace_id": getattr(record, "trace_id", None) or _trace_id.get(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            entry.update(fields)
        if record.exc_info:
            entry["error_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
        return json.dumps(entry, default=str)


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Log JSON lines to stderr (stdout is reserved for the stdio transport)."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(MaskingLogFilter())
    logger = logging.getLogger(LOGGER_NAME)
    logger.handlers[:] = [handler]
    logger.setLevel(level)
    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)
