"""Who may look for faces now, and what a crash during that means.

Looking for faces keeps the processor busy, so it happens for one clip at a time. The clip
that is open in the editor goes first, then an export, and what is done ahead of time last.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path

from .. import __version__, files, paths
from . import ffmpeg

log = logging.getLogger(__name__)

#: How often someone who waits checks whether they were cancelled.
POLL_S = 0.1

#: After this many crashes in the same clip, nobody tries again until there is another version.
MAX_CRASHES = 2

TRYING, CRASHED = ".trying", ".crashed"


class Urgency(IntEnum):
    AHEAD = 0
    EXPORT = 1
    #: Somebody looks at this clip.
    OPEN = 2


@dataclass(eq=False)
class _Turn:
    key: str
    urgency: Urgency
    #: Work ahead of time gives way. What it did for this clip is lost, which is seconds.
    give_way: threading.Event = field(default_factory=threading.Event)


class Turns:
    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._waiting: list[_Turn] = []
        self._busy: _Turn | None = None
        self._closing = False

    def open(self) -> None:
        self._closing = False

    def close(self) -> None:
        """The app closes, and nobody waits for a picture anymore."""
        with self._changed:
            self._closing = True
            self._changed.notify_all()

    def _next(self) -> _Turn:
        # The most urgent, and of those the last one asked for: that clip is on the screen.
        latest = max(range(len(self._waiting)), key=lambda i: (self._waiting[i].urgency, i))
        return self._waiting[latest]

    @contextmanager
    def take(
        self, key: str, urgency: Urgency, cancelled: Callable[[], bool]
    ) -> Iterator[Callable[[], bool]]:
        """Wait for a turn. Gives what tells the work to stop.

        Raises :class:`ffmpeg.Cancelled` when ``cancelled`` returns True meanwhile.
        """

        def gone() -> bool:
            return self._closing or cancelled()

        turn = _Turn(key, urgency)
        with self._changed:
            self._waiting.append(turn)
            try:
                while self._busy is not None or self._next() is not turn:
                    busy = self._busy
                    ahead = busy is not None and busy.urgency == Urgency.AHEAD
                    if busy and ahead and urgency > Urgency.AHEAD and busy.key != key:
                        busy.give_way.set()
                    if gone():
                        raise ffmpeg.Cancelled("Cancelled while waiting.")
                    self._changed.wait(POLL_S)
                self._busy = turn
            finally:
                self._waiting.remove(turn)
                self._changed.notify_all()
        try:
            yield lambda: turn.give_way.is_set() or gone()
        finally:
            with self._changed:
                self._busy = None
                self._changed.notify_all()


turns = Turns()


# --------------------------------------------------------------------------
# Crashes
# --------------------------------------------------------------------------


def _crashes(note: Path) -> int:
    with suppress(OSError, ValueError, KeyError, TypeError):
        saved = json.loads(note.read_text(encoding="utf-8"))
        if saved["version"] == __version__:
            return int(saved["crashes"])
    return 0


def gave_up(cache: Path) -> bool:
    """Whether the app stopped too often while it looked for faces in this clip."""
    return _crashes(cache.with_suffix(CRASHED)) >= MAX_CRASHES


@contextmanager
def noting(cache: Path) -> Iterator[None]:
    """Leave a note while a clip is being worked on. Only a crash leaves it behind.

    The networks and the video decoder run inside the app, so a strange video could take it
    down every time its project is opened.
    """
    note = cache.with_suffix(TRYING)
    crashed = cache.with_suffix(CRASHED)
    with suppress(OSError):  # on a full disk it goes without
        content = {"version": __version__, "crashes": _crashes(crashed) + 1}
        files.write_text(note, json.dumps(content))
    try:
        yield
    except BaseException:
        note.unlink(missing_ok=True)
        raise
    note.unlink(missing_ok=True)
    crashed.unlink(missing_ok=True)


def note_crashes() -> bool:
    """Whether the app stopped while it looked for faces. Call this when nothing runs yet."""
    found = False
    for note in paths.work_dir().glob(f"*/crops/*{TRYING}"):
        found = True
        log.warning("The app stopped during the framing of a clip.")
        with suppress(OSError):
            note.replace(note.with_suffix(CRASHED))
    return found
