"""Leave a website alone after it refused a video (SPECIFICATION.md, 7.2).

Kept in the database, so closing the app and opening it again is not a way around it.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from ..db import connection

log = logging.getLogger(__name__)

YOUTUBE = "youtube"

#: The first rest, and how long it becomes when the website refuses again and again.
PAUSE_S = 5 * 60.0
MAX_PAUSE_S = 60 * 60.0

#: After this long without another refusal, the next one counts as the first.
FORGET_S = 24 * 3600.0


@dataclass(frozen=True)
class _Rest:
    pause_s: float
    #: On two clocks, and the one that is done first counts. The clock of the computer can
    #: be set back, which would make a rest endless. The other one stands still while the
    #: computer sleeps.
    until: float
    until_monotonic: float

    def left(self) -> float:
        left = min(self.until - time.time(), self.until_monotonic - time.monotonic())
        return min(max(0.0, left), self.pause_s)


_lock = threading.Lock()
_rests: dict[str, _Rest] = {}


def _start(website: str, pause_s: float, left: float) -> None:
    """Remember a rest, also in the database. Only call this while holding the lock."""
    until = time.time() + left
    _rests[website] = _Rest(pause_s, until, time.monotonic() + left)
    try:
        with connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO website_rests (website, until, pause_s) VALUES (?, ?, ?)",
                (website, until, pause_s),
            )
    except sqlite3.Error as exc:  # mostly a full disk; until the app closes it still counts
        log.warning("The rest of a website could not be saved: %s", type(exc).__name__)


def load() -> None:
    """Take over what an earlier run of the app knew. Call this before any download."""
    with _lock:
        _rests.clear()
        now = time.time()
        with connection() as conn:
            conn.execute("DELETE FROM website_rests WHERE until < ?", (now - FORGET_S,))
            rows = conn.execute("SELECT website, until, pause_s FROM website_rests").fetchall()
        for website, until, saved_pause in rows:
            pause_s = min(saved_pause, MAX_PAUSE_S)
            if until - now > pause_s:
                # The clock was set back. Saved again, so the next start counts on from here.
                _start(website, pause_s, pause_s)
            else:
                left = max(0.0, until - now)
                _rests[website] = _Rest(pause_s, until, time.monotonic() + left)


def refused(website: str) -> None:
    """Start a rest, twice as long as the last one."""
    with _lock:
        last = _rests.get(website)
        recent = last is not None and time.time() - last.until < FORGET_S
        pause_s = min(MAX_PAUSE_S, 2 * last.pause_s) if last and recent else PAUSE_S
        _start(website, pause_s, pause_s)


def accepted(website: str) -> None:
    """A download worked, so the website has nothing against us."""
    with _lock:
        if _rests.pop(website, None) is None:
            return
        try:
            with connection() as conn:
                conn.execute("DELETE FROM website_rests WHERE website = ?", (website,))
        except sqlite3.Error as exc:
            log.warning("The end of a rest could not be saved: %s", type(exc).__name__)


def seconds_left(website: str) -> float:
    with _lock:
        rest = _rests.get(website)
    return rest.left() if rest else 0.0


def paused_until(website: str) -> str | None:
    """The moment of the next attempt, for the user. None when there is no rest."""
    left = seconds_left(website)
    if not left:
        return None
    return datetime.fromtimestamp(time.time() + left, UTC).isoformat(timespec="seconds")
