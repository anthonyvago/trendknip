"""How much longer something takes, when that can be said honestly."""

from __future__ import annotations

import time

#: Before this, the start of a step says little about the rest of it.
MIN_ELAPSED_S = 20.0
MIN_SHARE = 0.05


class Pace:
    """Follows a fraction that goes from 0 to 1."""

    def __init__(self) -> None:
        self.restart(0.0)

    def restart(self, fraction: float) -> None:
        self._from = self._now = fraction
        self._since = time.monotonic()

    def seconds_left(self, fraction: float) -> float | None:
        """None while it is too early to tell."""
        if fraction < self._now:  # it started over
            self.restart(fraction)
        self._now = fraction
        elapsed, share = time.monotonic() - self._since, fraction - self._from
        if elapsed < MIN_ELAPSED_S or share < MIN_SHARE:
            return None
        return elapsed / share * (1 - fraction)
