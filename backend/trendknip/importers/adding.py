"""Files that are being copied into the app right now, for a progress bar."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from .base import ProgressFn

_lock = threading.Lock()
_progress: dict[str, float] = {}


@contextmanager
def reporting(import_id: str | None) -> Iterator[ProgressFn]:
    """Keep the progress of an import under the name its caller made up."""
    if import_id is None:
        yield lambda _: None
        return

    def report(value: float) -> None:
        with _lock:
            _progress[import_id] = value

    report(0.0)
    try:
        yield report
    finally:
        with _lock:
            _progress.pop(import_id, None)


def progress_of(import_id: str) -> float | None:
    with _lock:
        return _progress.get(import_id)
