"""The time of the source against the time of the clip.

A clip runs from a start to an end in the source, without the parts that are cut out.
Everything that needs the one time or the other comes here: captions, sound, picture,
and the length of the clip. ``frontend/src/features/editor/clipTime.ts`` holds the same
rules for the preview; ``tests/data/timeline.json`` tests both.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Cut:
    """A part of the source that is not in the clip, in seconds of the source."""

    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


@dataclass(frozen=True)
class Timeline:
    start_s: float
    end_s: float
    #: In order, apart from each other, and between ``start_s`` and ``end_s``.
    cuts: Sequence[Cut] = ()
    #: What comes before the start in the clip: the user's own introduction.
    intro_s: float = 0.0

    @property
    def duration_s(self) -> float:
        return self.to_clip(self.end_s)

    def to_clip(self, time_s: float) -> float:
        """When the clip shows this moment. A moment in a cut gives the place of the cut.

        Goes on in a straight line before the start and after the end, also through the
        introduction, although the clip shows its first picture there.
        """
        removed = sum(min(max(time_s - c.start_s, 0.0), c.duration_s) for c in self.cuts)
        return self.intro_s + time_s - self.start_s - removed

    def to_source(self, time_s: float) -> float:
        """Which moment the clip shows. At a cut that is the first moment after it."""
        moment = self.start_s + time_s - self.intro_s
        for cut in self.cuts:
            if moment < cut.start_s:
                break
            moment += cut.duration_s
        return moment
