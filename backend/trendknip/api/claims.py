"""Keeps two requests from changing the same source at once."""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Iterator

from .errors import api_error

_claimed: set[str] = set()
_lock = threading.Lock()


@contextlib.contextmanager
def claim_source(source_id: str) -> Iterator[None]:
    """Hold this while attaching a file, deleting, or checking and creating a job."""
    with _lock:
        if source_id in _claimed:
            raise api_error(409, "busy", "Something else is changing this source.")
        _claimed.add(source_id)
    try:
        yield
    finally:
        with _lock:
            _claimed.discard(source_id)
