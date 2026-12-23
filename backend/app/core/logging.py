"""Logging configuration with secret redaction."""

from __future__ import annotations

import logging
import re

_REDACT_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"(veritas_session=)[^;\s]+", re.IGNORECASE),
    re.compile(
        r"((?:password|secret|api_key|token|authorization)\s*[=:]\s*['\"]?)([^'\"\s,;]+)",
        re.IGNORECASE,
    ),
]


class SecretRedactingFilter(logging.Filter):
    """Best-effort scrubber to prevent credentials or tokens from leaking into logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        sanitized = message
        for pattern in _REDACT_PATTERNS:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        if sanitized != message:
            record.msg = sanitized
            record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    redactor = SecretRedactingFilter()
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        root_logger.addHandler(handler)
    for handler in root_logger.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(redactor)
