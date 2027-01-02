"""How much room is left when several things fill the same drive at once.

A download or an export only sees what is free at this moment, and not what the work next
to it still has to write. Everything large promises its size here first.
"""

from __future__ import annotations

import contextlib
import itertools
import shutil
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .errors import Space

#: What the app leaves free, so the computer itself keeps working.
RESERVE_BYTES = 500_000_000


@dataclass(eq=False)
class Promise:
    """Room that running work still needs on one drive."""

    drive: int
    #: Bytes that still have to be written. The work itself lowers this.
    left: int
    #: Earlier promises go before later ones. Two that start together would otherwise each
    #: make room for the other, and neither would go on.
    number: int


_lock = threading.Lock()
_promises: set[Promise] = set()
_numbers = itertools.count(1)


def drive_of(place: Path) -> int:
    """The same number for two folders that share their space."""
    while not place.exists() and place != place.parent:
        place = place.parent
    return place.stat().st_dev


def promised(place: Path, *, before: Promise | None = None) -> int:
    """What running work still needs, or only the work that promised it earlier."""
    drive = drive_of(place)
    with _lock:
        return sum(
            max(0, p.left)
            for p in _promises
            if p.drive == drive and (before is None or p.number < before.number)
        )


def free(place: Path, *, before: Promise | None = None) -> int:
    """What new work can use, or the work that made this promise. ``place`` has to exist."""
    return max(0, shutil.disk_usage(place).free - promised(place, before=before))


def space_for(place: Path, size: int, *, before: Promise | None = None) -> Space:
    """What ``size`` more bytes on this drive take, and what there is."""
    while not place.exists() and place != place.parent:
        place = place.parent
    return Space(size + RESERVE_BYTES, free(place, before=before))


def missing(place: Path, size: int, *, before: Promise | None = None) -> Space | None:
    """The numbers when ``size`` more bytes do not fit, otherwise None."""
    space = space_for(place, size, before=before)
    return space if space.free_bytes < space.needed_bytes else None


@contextlib.contextmanager
def promise(place: Path, size: int) -> Iterator[Promise]:
    """Count ``size`` bytes as used up on this drive until the end of the block."""
    drive = drive_of(place)
    with _lock:
        made = Promise(drive, size, next(_numbers))
        _promises.add(made)
    try:
        yield made
    finally:
        with _lock:
            _promises.discard(made)
