from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

from procure_stat.request_id import request_id_var

_SENSITIVE_PATTERNS = (
    re.compile(r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;]+"),
    re.compile(r"(?i)(\bbearer\s+)[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)((?:cookie|set-cookie)\s*[:=]\s*)[^\r\n,;]+"),
    re.compile(
        r"(?i)(\b(?:api_token|access_token|refresh_token|password|"
        r"secret|session_secret_key)\b\s*[:=]\s*)"
        r"(['\"]?)[^\s,;'\"]+\2"
    ),
)


def sanitize_sensitive_data(value: str) -> str:
    """Redacts sensitive values from log messages and exception text."""
    sanitized = value

    for pattern in _SENSITIVE_PATTERNS:
        sanitized = pattern.sub(r"\1[REDACTED]", sanitized)

    return sanitized


class JsonFormatter(logging.Formatter):
    """Formats log records as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_sensitive_data(record.getMessage()),
        }

        request_id = request_id_var.get()
        if request_id is not None:
            log_entry["request_id"] = request_id

        if record.exc_info:
            exception = self.formatException(record.exc_info)
            log_entry["exception"] = sanitize_sensitive_data(exception)

        return json.dumps(log_entry, ensure_ascii=False)


def setup(level: str = "INFO") -> None:
    """Configures structured JSON logging at the application entry point."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    logging.basicConfig(
        level=level.upper(),
        handlers=[handler],
        force=True,
    )
