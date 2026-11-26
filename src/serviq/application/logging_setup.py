"""Structured JSON logging and sanitized correlation ID propagation."""

from __future__ import annotations

import json
import logging
import re
import sys
import uuid
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, TextIO

from serviq import PHASE_ID
from serviq.domain.enums import LogLevel

CORRELATION_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_BEARER_TOKEN_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_SENSITIVE_KEY_NAMES = frozenset(
    {
        "authorization",
        "password",
        "secret",
        "secret_token",
        "token",
        "api_key",
        "credential",
        "credentials",
        "bearer",
        "bearer_token",
        "access_token",
        "refresh_token",
    }
)

_correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    """Return active correlation ID for the current execution context."""
    return _correlation_id_var.get()


def set_correlation_id(correlation_id: str | None) -> Token[str | None]:
    """Bind correlation ID into the active context variable."""
    return _correlation_id_var.set(correlation_id)


def reset_correlation_id(token: Token[str | None]) -> None:
    """Restore previous correlation ID context."""
    _correlation_id_var.reset(token)


def normalize_correlation_id(raw: str | None) -> str:
    """Accept safe inbound X-Correlation-ID values or mint a clean UUID4."""
    if raw is not None:
        cleaned = _CONTROL_CHARS_RE.sub("", raw.strip())
        if CORRELATION_ID_PATTERN.match(cleaned):
            return cleaned
    return uuid.uuid4().hex


def _sanitize_string(raw: str) -> str:
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw)
    return _BEARER_TOKEN_RE.sub("Bearer [REDACTED]", cleaned)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.strip().lower()
    if normalized in _SENSITIVE_KEY_NAMES:
        return True
    return normalized.endswith(("_token", "_secret", "_password", "_api_key", "_credential"))


def sanitize_log_value(value: Any) -> Any:
    """Strip control characters and redact secret/credential values recursively."""
    if isinstance(value, str):
        return _sanitize_string(value)
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = _sanitize_string(str(k))
            sanitized[key_str] = (
                "[REDACTED]" if _is_sensitive_key(key_str) else sanitize_log_value(v)
            )
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize_log_value(item) for item in value]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _sanitize_string(str(value))


class JsonLogFormatter(logging.Formatter):
    """Emit single-line structured JSON log records."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "service": "serviq",
            "phase": PHASE_ID,
            "correlation_id": get_correlation_id(),
            "message": sanitize_log_value(record.getMessage()),
        }
        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict):
            sanitized_extras = sanitize_log_value(extra_fields)
            if isinstance(sanitized_extras, dict):
                payload.update(sanitized_extras)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(
    level: LogLevel,
    *,
    stream: TextIO | None = None,
    logger_name: str = "serviq",
) -> logging.Logger:
    """Configure a deterministic structured JSON logger without duplicate handlers."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(getattr(logging, level.value))
    logger.propagate = False

    for existing in list(logger.handlers):
        logger.removeHandler(existing)

    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setLevel(getattr(logging, level.value))
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    return logger


def log_event(
    logger: logging.Logger,
    level: int,
    message: str,
    *,
    event: str,
    **fields: Any,
) -> None:
    """Emit a structured event record with sanitized context metadata."""
    extra_payload: dict[str, Any] = {"event": event}
    extra_payload.update(fields)
    logger.log(level, message, extra={"extra_fields": extra_payload})
