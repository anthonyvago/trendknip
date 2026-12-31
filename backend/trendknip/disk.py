"""How much room is left when several things fill the same drive at once.

A download or an export only sees what is free at this moment, and not what the work next
to it still has to write. Everything large promises its size here first.
"""

from __future__ import annotations

import contextlib
import shutil
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(eq=False)
class Promise:
    """Room that running work still needs on one drive."""

    drive: int
    #: Bytes that still have to be written. The work itself lowers this.
    left: int


_lock = threading.Lock()
_promises: set[Promise] = set()


def drive_of(place: Path) -> int:
    """The same number for two folders that share their space."""
    while not place.exists() and place != place.parent:
        place = place.parent
    return place.stat().st_dev


def promised(place: Path, *, besides: Promise | None = None) -> int:
    drive = drive_of(place)
    with _lock:
        return sum(max(0, p.left) for p in _promises if p is not besides and p.drive == drive)


def free(place: Path, *, besides: Promise | None = None) -> int:
    """What new work can use. ``place`` has to exist."""
    return max(0, shutil.disk_usage(place).free - promised(place, besides=besides))


@contextlib.contextmanager
def promise(place: Path, size: int) -> Iterator[Promise]:
    """Count ``size`` bytes as used up on this drive until the end of the block."""
    made = Promise(drive_of(place), size)
    with _lock:
        _promises.add(made)
    try:
        yield made
    finally:
        with _lock:
            _promises.discard(made)
