"""What the server and the painter agree on. Without skia, which only the painter loads."""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Any

FPS = 30


@dataclass(frozen=True)
class Details:
    """What the words of a scene ask for, as far as it can be drawn."""

    people: int = 1
    #: One of the things of the setting "object".
    thing: str | None = None
    night: bool = False
    rain: bool = False
    snow: bool = False
    sad: bool = False
    #: Of the door in the tower, as "rrggbb".
    colour: str | None = None
    #: What a scene that is put together shows, as in create/shows.py.
    shows: dict[str, Any] | None = None


def number_of(*parts: object) -> int:
    """The same number for the same parts, on every computer and in every run."""
    return zlib.crc32("|".join(map(str, parts)).encode())
