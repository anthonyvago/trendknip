"""Who may do what at the same time (SPECIFICATION.md, 5.6).

Every job has a thread of its own and asks for a place before each step. While it waits it
holds nothing, so a job that waits for the speech recognition never keeps another one from
downloading. All rules about the order and the number of places are here.
"""

from __future__ import annotations

import itertools
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from ..errors import JobCancelled
from ..importers import refusals

#: How often a waiting job looks whether it was cancelled, or whether a pause is over.
POLL_S = 0.2


@dataclass(frozen=True)
class Place:
    """Something of which there are only a few, such as the attention of one website."""

    name: str
    count: int = 1


@dataclass(frozen=True)
class Need:
    """What a step uses. Without places it never waits for a normal job."""

    places: tuple[Place, ...] = ()
    #: Rest for the last of the places before the next job gets it.
    pause_s: float = 0.0
    #: For a download: who delivers the video.
    website: str = ""
    #: The source that is downloaded. Another job can bring the same one.
    source_id: str = ""
    #: How far along the video is. What is nearly done goes first: the work stays the same,
    #: and somebody has clips to look at sooner.
    nearly_done: int = 0
    #: The job needs the same place again within seconds, to finish what it began.
    comes_back: bool = False

    @property
    def download(self) -> bool:
        """Downloads run in a process of their own, so they cannot bring down the app."""
        return bool(self.website)


#: Work that wants the whole computer, in the order a video goes through it.
_COMPUTER = Place("computer")
SPEECH = Need((_COMPUTER,))
SPEECH_AND_ON = Need((_COMPUTER,), comes_back=True)
MODEL_HERE = Need((_COMPUTER,), nearly_done=1)
#: Clip by clip, so what the user puts first does not wait for all of them.
FRAMING = Need((_COMPUTER,), nearly_done=2, comes_back=True)

#: How long the computer is kept for a job that comes back. Choosing moments without AI takes
#: less, also for a video of hours.
COMES_BACK_S = 15.0

PREPARE = Need((Place("prepare", 2),))
NOTHING = Need()

MAX_DOWNLOADS = 3

#: Between two downloads from one website, so projects that wait do not look like a robot
#: that asks for the next video the moment it has one.
DOWNLOAD_PAUSE_S = 10.0


def download_from(website: str, source_id: str = "") -> Need:
    """One download at a time per website."""
    places = (Place("downloads", MAX_DOWNLOADS), Place(f"website {website}"))
    return Need(places, pause_s=DOWNLOAD_PAUSE_S, website=website, source_id=source_id)


def ask_server(address: str, *, jobs: int) -> Need:
    return Need((Place(f"server {address}", jobs),))


@dataclass(eq=False)
class _Ask:
    job_id: str
    need: Need
    #: Nothing else of the same kind may run: this job was there at a crash.
    alone: bool
    granted: bool = False

    def clashes_with(self, other: _Ask) -> bool:
        return (self.alone or other.alone) and self.need.download == other.need.download


@dataclass
class Lanes:
    """Gives places to jobs: what is nearly done first, and then in the order of their start."""

    _changed: threading.Condition = field(default_factory=threading.Condition)
    _waiting: list[_Ask] = field(default_factory=list)
    _held: list[_Ask] = field(default_factory=list)
    _rest_until: dict[str, float] = field(default_factory=dict)
    #: Until when the computer is kept for a job.
    _coming_back: dict[str, float] = field(default_factory=dict)
    _turn: dict[str, int] = field(default_factory=dict)
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1))

    def join(self, job_id: str) -> None:
        """Give a job its turn. The order of these calls is the order in every lane."""
        with self._changed:
            self._turn[job_id] = next(self._numbers)

    def leave(self, job_id: str) -> None:
        with self._changed:
            self._turn.pop(job_id, None)
            self._coming_back.pop(job_id, None)
            self._grant()

    def expect(self, job_id: str) -> None:
        """Keep the computer for work that is about to ask for it."""
        with self._changed:
            self._coming_back[job_id] = time.monotonic() + COMES_BACK_S

    def put_first(self, job_id: str) -> bool:
        """Let a job go before all others. What is running goes on."""
        with self._changed:
            if job_id not in self._turn:
                return False
            self._turn[job_id] = -next(self._numbers)
            self._grant()
            return True

    def is_here(self, source_id: str) -> None:
        """A video has arrived, so whoever waits to download the same one can go on."""
        with self._changed:
            for ask in self._waiting:
                if ask.need.source_id == source_id:
                    ask.need = NOTHING
            self._grant()

    def website_for(self, job_id: str) -> str:
        """The website a job waits for, or nothing."""
        with self._changed:
            return next((a.need.website for a in self._waiting if a.job_id == job_id), "")

    def line(self, job_id: str) -> tuple[int, str | None] | None:
        """The place of a waiting job among those that want the same, and who is busy there."""
        with self._changed:
            mine = next((ask for ask in self._waiting if ask.job_id == job_id), None)
            if mine is None:
                return None
            names = {place.name for place in mine.need.places}

            def wants_the_same(ask: _Ask) -> bool:
                return any(place.name in names for place in ask.need.places)

            turn = self._turn.get(job_id, 0)
            before = sum(
                self._turn.get(ask.job_id, 0) < turn and wants_the_same(ask)
                for ask in self._waiting
            )
            busy = next((ask.job_id for ask in self._held if wants_the_same(ask)), None)
            return before + 1, busy

    def _rest(self, name: str, seconds: float) -> None:
        until = time.monotonic() + seconds
        self._rest_until[name] = max(until, self._rest_until.get(name, 0.0))

    def is_first(self, job_id: str) -> bool:
        """Whether the user put this job before the others, and no other one after that."""
        with self._changed:
            turn = self._turn.get(job_id, 0)
            return turn < 0 and turn == min(self._turn.values())

    @contextmanager
    def enter(
        self,
        job_id: str,
        need: Need,
        *,
        alone: bool = False,
        cancelled: Callable[[], bool] = lambda: False,
        on_wait: Callable[[], None] = lambda: None,
    ) -> Iterator[None]:
        """Wait for a turn, and hold the places until the end of the ``with`` block.

        ``on_wait`` is called once, without a lock, when there is really something to wait
        for. Raises :class:`JobCancelled` when the job is cancelled meanwhile.
        """
        ask = _Ask(job_id, need, alone)
        with self._changed:
            self._waiting.append(ask)
            if _COMPUTER in need.places:
                self._coming_back.pop(job_id, None)
            self._grant()
            must_wait = not ask.granted
        try:
            if must_wait:
                on_wait()
                with self._changed:
                    while not ask.granted:
                        if cancelled():
                            raise JobCancelled("Cancelled while waiting.")
                        self._changed.wait(POLL_S)
                        self._grant()
            yield
        finally:
            self._release(ask)

    def _release(self, ask: _Ask) -> None:
        with self._changed:
            if ask in self._waiting:
                self._waiting.remove(ask)
            if ask in self._held:
                self._held.remove(ask)
                if ask.need.comes_back:
                    self._coming_back[ask.job_id] = time.monotonic() + COMES_BACK_S
                if ask.need.pause_s:
                    self._rest(ask.need.places[-1].name, ask.need.pause_s)
            self._grant()

    def _is_put_first(self, ask: _Ask) -> bool:
        return self._turn.get(ask.job_id, 0) < 0

    def _order(self, ask: _Ask) -> tuple[bool, int, int]:
        """What the user put first, then what is nearly done, then the order of the start."""
        turn = self._turn.get(ask.job_id, 0)
        return (not self._is_put_first(ask), -ask.need.nearly_done, turn)

    def _grant(self) -> None:
        """Hand out what is free. Only call this while holding the lock."""
        now = time.monotonic()
        used = Counter(place.name for ask in self._held for place in ask.need.places)
        passed_over: list[_Ask] = []
        changed = False
        kept = any(until > now for until in self._coming_back.values())
        for ask in sorted(self._waiting, key=self._order):
            begins = _COMPUTER in ask.need.places and not ask.need.nearly_done
            if kept and begins and not self._is_put_first(ask):
                continue
            if (ask.need.website and refusals.seconds_left(ask.need.website) > 0) or any(
                self._rest_until.get(place.name, 0) > now for place in ask.need.places
            ):
                # Not even a job that has to be alone may hold up the others for that long.
                continue
            free = all(used[place.name] < place.count for place in ask.need.places)
            # Whoever has to be alone would wait forever if later ones slipped in between.
            clashes = any(ask.clashes_with(other) for other in (*self._held, *passed_over))
            if not free or clashes:
                if ask.alone:
                    passed_over.append(ask)
                continue
            self._waiting.remove(ask)
            self._held.append(ask)
            used.update(place.name for place in ask.need.places)
            ask.granted = changed = True
        if changed:
            self._changed.notify_all()
