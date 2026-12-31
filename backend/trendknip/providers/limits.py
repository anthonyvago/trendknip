"""How many questions one service gets at the same time, from all projects together."""

from __future__ import annotations

import asyncio
import threading
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

#: Every project has an event loop of its own, so waiting cannot use asyncio's locks.
POLL_S = 0.05

_lock = threading.Lock()
_asking: Counter[str] = Counter()


def _take(server: str, limit: int) -> bool:
    with _lock:
        if _asking[server] >= limit:
            return False
        _asking[server] += 1
        return True


@asynccontextmanager
async def slot(server: str, limit: int) -> AsyncIterator[None]:
    """Wait until fewer than ``limit`` questions to this server are open."""
    while not _take(server, limit):
        await asyncio.sleep(POLL_S)
    try:
        yield
    finally:
        with _lock:
            _asking[server] -= 1
