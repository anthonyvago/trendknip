"""Logging to a rotating file in the data directory.

Log files must not contain keys or complete transcripts (SPECIFICATION.md,
13.2). Code should not log them in the first place; the filter here is the
safety net for keys that end up in an exception message of a library.
"""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler

from . import paths

LOG_NAME = "backend.log"

_KEY_SHAPES = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|AIza[A-Za-z0-9_\-]{20,}"
    r"|(?i:(?:api[_-]?key|key|token|sig|authorization)[\"']?\s*[=:]\s*[\"']?(?:bearer\s+)?)"
    r"[A-Za-z0-9_\-.]{8,})"
)


def redact(text: str) -> str:
    return _KEY_SHAPES.sub("[redacted]", text)


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def configure(level: int = logging.INFO) -> None:
    """Send all logging to the log file and to stderr."""
    paths.ensure_layout()
    formatter = RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    file_handler = RotatingFileHandler(
        paths.logs_dir() / LOG_NAME, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    stream_handler = logging.StreamHandler()
    for handler in (file_handler, stream_handler):
        handler.setFormatter(formatter)

    logging.basicConfig(level=level, handlers=[file_handler, stream_handler], force=True)
    # Request URLs of outgoing calls carry API keys as query parameters.
    for noisy in ("httpx", "httpcore", "httpx2", "urllib3", "google_genai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
