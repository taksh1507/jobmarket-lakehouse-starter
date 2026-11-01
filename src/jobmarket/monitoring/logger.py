"""Structured and secret-safe logging."""
import logging
import re
import sys
from typing import Any, Dict

_SENSITIVE_PATTERNS = [
    re.compile(r"(api[_-]?key=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(token=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(password=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(secret=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(app_key=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(app_id=)([^&\s]+)", re.IGNORECASE),
    re.compile(r"(Authorization:\s*Bearer\s+)(\S+)", re.IGNORECASE),
    re.compile(r"(Authorization:\s*Token\s+)(\S+)", re.IGNORECASE),
    re.compile(r"(Authorization-Key:\s*)(\S+)", re.IGNORECASE),
]


def mask_secrets(text: str) -> str:
    """Mask credentials and sensitive strings in URLs, headers, or messages."""
    if not text:
        return text
    result = text
    for pattern in _SENSITIVE_PATTERNS:
        result = pattern.sub(r"\1***", result)
    return result


class SecretMaskingFormatter(logging.Formatter):
    """Logging formatter that intercepts and sanitizes secrets."""
    def format(self, record: logging.LogRecord) -> str:
        original = super().format(record)
        return mask_secrets(original)


def get_logger(name: str = "jobmarket", level: str = "INFO") -> logging.Logger:
    """Create or retrieve a preconfigured secret-safe logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(SecretMaskingFormatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger

