"""Files that are being copied into the app right now: how far, and stopping them."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from .base import ImportFailed

_lock = threading.Lock()


@dataclass(eq=False)
class _Copy:
    #: Made up by the caller, who can ask about it and stop it.
    import_id: str | None
    progress: float = 0.0
    cancelled: bool = False

    def __call__(self, value: float) -> None:
        """The progress function of the import. It stops the import by raising."""
        if self.cancelled:
            raise ImportFailed("cancelled", "Stopped by the user.")
        self.progress = value


_copies: list[_Copy] = []


@contextmanager
def copying(import_id: str | None = None) -> Iterator[_Copy]:
    copy = _Copy(import_id)
    with _lock:
        _copies.append(copy)
    try:
        yield copy
    finally:
        with _lock:
            _copies.remove(copy)


def _find(import_id: str) -> _Copy | None:
    with _lock:
        return next((copy for copy in _copies if copy.import_id == import_id), None)


def progress_of(import_id: str) -> float | None:
    copy = _find(import_id)
    return copy.progress if copy else None


def cancel(import_id: str) -> None:
    if copy := _find(import_id):
        copy.cancelled = True


def is_working() -> bool:
    with _lock:
        return bool(_copies)
