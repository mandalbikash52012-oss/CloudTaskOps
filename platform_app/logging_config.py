"""Loki-friendly structured JSON logging for the platform.

stdout receives exactly one JSON object per log record. Only an allowlist of
non-sensitive structured fields and the log message are serialised: request
bodies, headers (including Authorization/Cookie), query strings, CSRF tokens
and credentials are never logged. Exception tracebacks are reduced to the
exception type name, which avoids leaking values embedded in stack frames.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from flask import Flask

# Structured fields safe to pass via ``extra={...}``. Anything not listed here
# is dropped, so a caller cannot accidentally log a password or API token.
SAFE_EXTRA_KEYS = frozenset(
    {
        "event",
        "status",
        "method",
        "endpoint",
        "duration_ms",
        "kind",
        "result",
        "count",
        "deleted",
        "workspace_id",
        "reason",
    }
)


class JSONFormatter(logging.Formatter):
    """Render a LogRecord as a single compact JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in SAFE_EXTRA_KEYS:
            if key in record.__dict__:
                payload[key] = record.__dict__[key]
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception_type"] = record.exc_info[0].__name__
        # json.dumps escapes embedded newlines, preserving one JSON object/line.
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(app: Flask) -> None:
    """Replace the app logger's handlers with a stdout JSON handler."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    handler.setLevel(app.config.get("LOG_LEVEL", "INFO"))

    logger = app.logger
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(app.config.get("LOG_LEVEL", "INFO"))
    logger.propagate = False
