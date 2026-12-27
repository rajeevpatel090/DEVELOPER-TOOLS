"""Structured logging (JSON by default) with secret redaction."""

from __future__ import annotations

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(whsec_[A-Za-z0-9_]+)"), "[REDACTED]"),
    (re.compile(r"((?:sk|rk)_(?:test|live)_[A-Za-z0-9_]+)"), "[REDACTED]"),
    (re.compile(r"(Bearer\s+[A-Za-z0-9._\-]+)", re.IGNORECASE), "Bearer [REDACTED]"),
    (
        re.compile(r"(postgres(?:ql)?(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE),
        r"\1[REDACTED]\3",
    ),
)


def redact_secrets(text: str) -> str:
    sanitized = text
    for pattern, replacement in _REDACT_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class JsonLogFormatter(logging.Formatter):
    """Render each log record as one compact JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
            "request_id": request_id_var.get(),
        }
        for key in ("method", "path", "status_code", "latency_ms"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class TextLogFormatter(logging.Formatter):
    """Human-readable redacted formatter for optional local debugging."""

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        return redact_secrets(base)


def configure_logging(level: str = "INFO", log_format: str = "json") -> None:
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    if log_format.lower() == "text":
        handler.setFormatter(
            TextLogFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
    else:
        handler.setFormatter(JsonLogFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(numeric_level)
