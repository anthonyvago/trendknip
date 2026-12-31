"""Logging to a rotating file in the data directory.

Log files must not contain keys, transcripts, titles, or names of videos
(SPECIFICATION.md, 13.2). Code should not log them in the first place. The formatter
here is the safety net: it takes out keys and paths, because the name of a clip is in
its path, and it never writes the message of an unknown exception.
"""

from __future__ import annotations

import copy
import logging
import re
import traceback
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from types import TracebackType

from . import paths
from .errors import describe

LOG_NAME = "backend.log"

_KEY_SHAPES = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|AIza[A-Za-z0-9_\-]{20,}"
    r"|(?i:(?:api[_-]?key|key|token|sig|authorization)[\"']?\s*[=:]\s*[\"']?(?:bearer\s+)?)"
    r"[A-Za-z0-9_\-.]{8,})"
)


#: A path up to a file name that ends the text or stands before ": reason", or else
#: the rest of the line: a title can hold any character. Addresses of our own API
#: have no names in them.
_PATHS = re.compile(
    r"(?:(?<=[\s'\"(=:])|^)(?:~[\\/]|/(?!(?:api|media)/)\w|[A-Za-z]:[\\/]|\\\\)"
    r"(?:.*\.(?:mp4|mov|mkv|webm|m4v|mp3|wav|m4a|srt|ass|jpg|json)(?=['\"]?(?::\s|$))|.*)",
    re.IGNORECASE,
)
_FRAME = re.compile(r'\s+File ".+", line \d+, in \S+')


def redact(text: str) -> str:
    return _KEY_SHAPES.sub("[redacted]", text)


def _without_paths(text: str) -> str:
    return "\n".join(
        line if _FRAME.fullmatch(line) else _PATHS.sub("[path]", line) for line in text.split("\n")
    )


def _chain(error: BaseException | None) -> Iterator[BaseException]:
    """The error and what caused it, first cause first."""
    if error is None:
        return
    yield from _chain(
        error.__cause__ or (None if error.__suppress_context__ else error.__context__)
    )
    yield error


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        record = copy.copy(record)
        if isinstance(record.args, tuple):
            record.args = tuple(
                describe(arg) if isinstance(arg, BaseException) else arg for arg in record.args
            )
        record.msg, record.args = _without_paths(record.getMessage()), None
        # Another formatter may have left its own text, with the messages in it.
        record.exc_text = None
        return redact(super().format(record))

    def formatException(  # noqa: N802 - name of the standard library
        self,
        ei: tuple[type[BaseException], BaseException, TracebackType | None]
        | tuple[None, None, None],
    ) -> str:
        parts = [
            "Traceback (most recent call last):\n"
            + "".join(traceback.format_tb(error.__traceback__))
            + _without_paths(describe(error))
            for error in _chain(ei[1])
        ]
        return "\n\nThe above exception was the direct cause of the following exception:\n\n".join(
            parts
        )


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
