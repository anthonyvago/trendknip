"""Gets all sets of voices by itself, one after the other, without the user noticing much.

What is fetched, in order: a set that a video waits for, one that the user chose a voice of, and
then the rest, smallest first. One at a time. It makes way for speech and face models, starts
again by itself after an error, and goes on where it was after the app closed. A set that the
user deleted stays away until they ask for it.
"""

from __future__ import annotations

import contextlib
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from ... import config, disk, models
from ...errors import JobCancelled, Space
from ...models import ModelDownloadError
from . import local
from .base import VoiceError
from .local import LocalVoices

log = logging.getLogger(__name__)

#: "1" keeps the tests from downloading a gigabyte.
ENV_OFF = "TRENDKNIP_NO_VOICE_DOWNLOAD"
#: What has to stay free after a set that nobody asked for.
SPARE_BYTES = 3_000_000_000
POLL_S = 0.5
#: Pauses after an error grow up to this. A video that waits is tried more often.
FIRST_PAUSE_S = 15.0
LONGEST_PAUSE_S = 300.0
LONGEST_PAUSE_WANTED_S = 30.0

State = Literal["ready", "coming", "queued", "retrying", "no_space", "away"]


@dataclass(frozen=True)
class SetStatus:
    state: State
    #: From 0 to 1, also of what an earlier start of the app received.
    progress: float
    #: With ``no_space``.
    space: Space | None = None


@dataclass
class _Trouble:
    since: float
    times: int


class Fetcher:
    def __init__(self) -> None:
        self._closing = threading.Event()
        self._changed = threading.Event()
        self._thread: threading.Thread | None = None
        #: Sets that the user asked for since the app started, the last one first.
        self._asked: list[str] = []
        #: One entry for each video that waits, the last one first.
        self._waited_for: list[str] = []
        self._trouble: dict[str, _Trouble] = {}
        self._no_space: dict[str, Space] = {}
        self._now: str | None = None

    def start(self) -> None:
        if os.environ.get(ENV_OFF) == "1":
            return
        self._closing.clear()
        self._thread = threading.Thread(target=self._run, name="voice-sets", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._closing.set()
        self._changed.set()
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None

    # -- for the rest of the app ------------------------------------------

    def put_first(self, set_id: str) -> None:
        """The user wants a voice of this set now."""
        self._asked = [set_id, *(one for one in self._asked if one != set_id)]
        self._try_again(set_id)

    def wait_for(
        self, one: LocalVoices, on_progress: Callable[[float], None], cancelled: Callable[[], bool]
    ) -> None:
        """A video needs this set. Without internet it keeps waiting, until the user stops it."""
        self._waited_for.insert(0, one.id)
        self._try_again(one.id)
        try:
            while not one.is_installed():
                if cancelled():
                    raise JobCancelled("The video was stopped.")
                if not may_fetch(one.id):
                    raise VoiceError("The voice is not downloaded.", "voice_model_missing")
                if space := self._no_space.get(one.id):
                    raise ModelDownloadError("No room for the voices.", "disk_full", space)
                on_progress(models.received_share(one.model_id))
                time.sleep(0.2)
        finally:
            self._waited_for.remove(one.id)

    def _try_again(self, set_id: str) -> None:
        """Now that somebody asks, less room has to stay free, and no pause counts."""
        self._trouble.pop(set_id, None)
        self._no_space.pop(set_id, None)
        self._changed.set()

    def status(self, one: LocalVoices) -> SetStatus:
        if one.is_installed():
            return SetStatus("ready", 1.0)
        progress = models.received_share(one.model_id)
        if one.id not in self._queue():
            return SetStatus("away", progress)
        if space := self._no_space.get(one.id):
            return SetStatus("no_space", progress, space)
        if one.id in self._trouble:
            return SetStatus("retrying", progress)
        return SetStatus("coming" if self._now == one.id else "queued", progress)

    # -- the work ----------------------------------------------------------

    def _run(self) -> None:
        while not self._closing.is_set():
            try:
                one = self._next()
                if one:
                    self._fetch(one)
                    continue
            except Exception as exc:
                log.warning("Getting the voices stopped for now (%s).", type(exc).__name__)
            self._changed.wait(2)
            self._changed.clear()

    def _queue(self) -> list[str]:
        """Ids of the sets that are wanted, in order, also those that are there."""
        create = config.load().create
        order = [one.id for one in local.SETS]
        own = [name for name in order if name in create.voice_sets]
        rest = [name for name in order if create.auto_voices]
        queue = dict.fromkeys([*self._waited_for, *self._asked, *own, *rest])
        return [name for name in queue if may_fetch(name, create)]

    def _next(self) -> LocalVoices | None:
        if models.is_downloading():  # a speech or face model, which somebody waits for
            return None
        sets = {one.id: one for one in local.SETS}
        for name in self._queue():
            one = sets[name]
            if not one.is_installed() and not self._rests(name) and self._fits(one):
                return one
        return None

    def _rests(self, name: str) -> bool:
        trouble = self._trouble.get(name)
        if trouble is None:
            return False
        longest = LONGEST_PAUSE_WANTED_S if name in self._waited_for else LONGEST_PAUSE_S
        pause = min(longest, FIRST_PAUSE_S * 2 ** (trouble.times - 1))
        return time.monotonic() - trouble.since < pause

    def _fits(self, one: LocalVoices) -> bool:
        spec = models.MODELS[one.model_id]
        left = round(spec.size_bytes * (1 - models.received_share(one.model_id)))
        wanted = one.id in self._waited_for or one.id in self._asked
        spare = 0 if wanted else SPARE_BYTES - disk.RESERVE_BYTES
        if space := disk.missing(spec.partial_folder, left + spare):
            if one.id not in self._no_space:
                log.info("No room for the voices of %s.", one.id)
            self._no_space[one.id] = space
            return False
        self._no_space.pop(one.id, None)
        return True

    def _fetch(self, one: LocalVoices) -> None:
        self._now = one.id
        try:
            download, _ = models.start_download(one.model_id, quiet=True)
            while not download.finished.wait(POLL_S):
                if self._has_to_stop(one):
                    download.cancel.set()
                    download.finished.wait()
                    return
        finally:
            self._now = None
        if download.error is None:
            self._trouble.pop(one.id, None)
            return
        # The next look at the disk says so, when that is what went wrong.
        earlier = self._trouble.get(one.id)
        self._trouble[one.id] = _Trouble(time.monotonic(), earlier.times + 1 if earlier else 1)

    def _has_to_stop(self, one: LocalVoices) -> bool:
        """What was received stays, so nothing is lost by making way."""
        if self._closing.is_set() or models.is_downloading():
            return True
        queue = self._queue()
        if one.id not in queue:
            return True
        ahead = queue[: queue.index(one.id)]
        sets = {each.id: each for each in local.SETS}
        return any(
            not sets[name].is_installed() and not self._rests(name) and self._fits(sets[name])
            for name in ahead
        )


def may_fetch(set_id: str, create: config.CreateSettings | None = None) -> bool:
    """Whether the user wants this set: by asking for it, or by leaving it to the app."""
    create = create or config.load().create
    if set_id in create.voice_sets:
        return True
    return create.auto_voices and set_id not in create.deleted_voice_sets


def ask_for(ids: list[str]) -> None:
    """The user wants these sets, also when they were deleted before."""

    def add(settings: config.Settings) -> config.Settings:
        create = settings.create
        create.voice_sets = sorted({*create.voice_sets, *ids})
        create.deleted_voice_sets = [one for one in create.deleted_voice_sets if one not in ids]
        return settings

    config.update(add)
    for one in reversed(ids):
        fetcher.put_first(one)


def forget(set_id: str) -> None:
    """The user deleted this set, so it does not come back by itself."""

    def remove(settings: config.Settings) -> config.Settings:
        create = settings.create
        create.voice_sets = [one for one in create.voice_sets if one != set_id]
        create.deleted_voice_sets = sorted({*create.deleted_voice_sets, set_id})
        return settings

    config.update(remove)
    with contextlib.suppress(ValueError):
        fetcher._asked.remove(set_id)


def usable(one: LocalVoices) -> bool:
    """Whether its voices may speak: the set is there, and its rules were accepted."""
    return one.is_installed() and not terms_missing(one)


def terms_missing(one: LocalVoices) -> bool:
    return one.needs_terms and one.id not in config.load().create.voice_terms


def accept_terms(ids: list[str]) -> None:
    def add(settings: config.Settings) -> config.Settings:
        settings.create.voice_terms = sorted({*settings.create.voice_terms, *ids})
        return settings

    config.update(add)


#: Process-wide.
fetcher = Fetcher()
