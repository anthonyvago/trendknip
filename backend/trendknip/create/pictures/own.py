"""The user's own footage: another part of it behind every scene."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import numpy as np

from ...db import footage_store
from ...db.footage_store import Footage
from ...importers.base import ImportFailed
from .. import footage as library
from ..model import Cost, Picture
from .base import Fetch, PictureError, SourceState, Wish

#: The start and end of a recording are often a menu or a loading screen.
EDGE_S = 4.0
EDGE_SHARE = 0.03
#: Seconds more than the scene lasts, because a cut is never exact.
MARGIN_S = 0.6
#: Places to choose from per file. More does not give a better choice.
MAX_PLACES = 400


class OwnFootage:
    id = "own"
    kind: Literal["image", "video", "both"] = "video"

    def state(self) -> SourceState:
        if any(Path(f.path).is_file() for f in footage_store.list_all()):
            return SourceState(ready=True)
        return SourceState(ready=False, error_code="footage_missing")

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """A part that is in none of ``used``, and if possible in no earlier video either.

        ``ref`` is the id of the file and the length of the part, which the next scenes
        need to stay clear of it.
        """
        length = round(wish.duration_s + MARGIN_S, 2)
        taken: dict[str, list[tuple[float, float]]] = {}
        for picture in used:
            if picture.source == self.id:
                footage_id, seconds = _read(picture.ref)
                part = (picture.from_s, picture.from_s + seconds)
                taken.setdefault(footage_id, []).append(part)
        earlier = footage_store.list_parts()
        rng = np.random.default_rng([wish.seed & 0xFFFFFFFF, wish.scene, len(used)])

        best: tuple[float, float, str, float] | None = None
        for footage in footage_store.list_all():
            if not Path(footage.path).is_file():
                continue
            for start in _places(footage, length, rng):
                end = start + length
                if _overlap(start, end, taken.get(footage.id, ())):
                    continue
                seen = _overlap(start, end, earlier.get(footage.id, ()))
                candidate = (seen, float(rng.random()), footage.id, start)
                best = min(best, candidate) if best else candidate
        if best is None:
            return None
        return Picture(source=self.id, ref=f"{best[2]}:{length}", kind="video", from_s=best[3])

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        """The file of the user itself. The core only reads the part."""
        footage_id, length = _read(picture.ref)
        footage = footage_store.get(footage_id)
        if footage is None or not Path(footage.path).is_file():
            raise PictureError("picture_missing", "The footage is not there any more.")
        try:
            # It can be another file than when it was added.
            info = library.check(Path(footage.path))
        except ImportFailed as exc:
            raise PictureError("picture_failed", str(exc)) from exc
        if picture.from_s + wish.duration_s > info.duration_s + 0.1:
            raise PictureError("picture_missing", "The footage is shorter than before.")
        footage_store.add_part(footage.id, picture.from_s, picture.from_s + length)
        to.progress(1.0)
        return Path(footage.path)


def _read(ref: str) -> tuple[str, float]:
    footage_id, _, length = ref.partition(":")
    try:
        return footage_id, max(0.0, float(length))
    except ValueError:
        return footage_id, 0.0


def _places(footage: Footage, length: float, rng: np.random.Generator) -> list[float]:
    """Where a part can start: next to each other, from a place that differs every time."""
    edge = min(EDGE_S, footage.duration_s * EDGE_SHARE)
    first, last = edge, footage.duration_s - edge - length
    if last < first:
        first, last = 0.0, footage.duration_s - length
    if last < 0:
        return []
    step = max(length / 2, (last - first) / MAX_PLACES)
    starts = np.arange(first + float(rng.random()) * min(step, last - first), last + 0.01, step)
    return [round(float(start), 2) for start in (*starts, first)]


def _overlap(start: float, end: float, parts: Sequence[tuple[float, float]]) -> float:
    return sum(max(0.0, min(end, b) - max(start, a)) for a, b in parts)
