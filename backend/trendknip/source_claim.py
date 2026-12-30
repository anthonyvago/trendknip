"""Keeps two actions from working on the same source at once."""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Iterator

_claimed: set[str] = set()
_lock = threading.Lock()


class SourceBusy(RuntimeError):
    """Something else is changing this source or starting a job for it."""


@contextlib.contextmanager
def claim_source(source_id: str) -> Iterator[None]:
    """Hold this while attaching a file, and while checking and creating a job."""
    with _lock:
        if source_id in _claimed:
            raise SourceBusy("This source is in use.")
        _claimed.add(source_id)
    try:
        yield
    finally:
        with _lock:
            _claimed.discard(source_id)
