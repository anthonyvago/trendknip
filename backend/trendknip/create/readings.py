"""Lets every voice read a finished story in the background, so another voice is there at once.

Newest video first, and the set of the recommended voice before the other sets that are there.
Nothing is downloaded for this. It only works while nothing else does, sentence by sentence, so
it is out of the way within a second or two. What it makes is kept next to the video, goes with
the video, and has a limit: the oldest videos lose it first.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from .. import activity, disk, power
from ..db import creation_store, reset_connections
from ..pipeline import ffmpeg
from . import project, speech
from .maker import recommended_for, voice_of
from .model import ComputerVoice, Creation, Video
from .voices import registry
from .voices.base import Voice, VoiceError
from .voices.fetching import usable
from .voices.local import SETS, LocalVoices, set_of

log = logging.getLogger(__name__)

#: For all videos together. One English video with all its voices is about 20 MB.
LIMIT_BYTES = 400_000_000
#: Leave this much on the disk for everything else.
SPARE_BYTES = 3_000_000_000
POLL_S = 3.0
#: After a voice that failed, so a broken model does not start over and over.
REST_S = 600.0


class Readings:
    def __init__(self) -> None:
        self._closing = threading.Event()
        self._changed = threading.Event()
        self._thread: threading.Thread | None = None
        #: What the user clicked, before anything else.
        self._first: tuple[str, str] | None = None
        #: Sets that failed, and until when they rest.
        self._resting: dict[str, float] = {}

    def start(self) -> None:
        self._closing.clear()
        self._thread = threading.Thread(target=self._run, name="readings", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._closing.set()
        self._changed.set()
        for one in SETS:
            one.stop()
        if self._thread:
            self._thread.join(timeout=5)

    def put_first(self, video_id: str, voice_id: str) -> None:
        """The user listens to this voice, so the rest of the story comes next."""
        self._first = (video_id, voice_id)
        self._changed.set()

    def _run(self) -> None:
        try:
            while not self._closing.is_set():
                worked = False
                try:
                    if self._first or not self._has_to_wait():
                        worked = self._one()
                except ffmpeg.Cancelled:
                    continue
                except Exception as exc:
                    log.warning("Reading ahead stopped for now (%s).", type(exc).__name__)
                if not worked:
                    self._changed.wait(POLL_S)
                    self._changed.clear()
        finally:
            reset_connections()

    def _has_to_wait(self) -> bool:
        return bool(activity.current()) or power.on_battery()

    def _one(self) -> bool:
        """Read one sentence. False when there is nothing left to do."""
        for creation, video, voice, engine in self._wanted():
            if time.monotonic() < self._resting.get(engine.id, 0):
                continue
            folder = folder_of(creation, video)
            text = next(
                (t for t in texts_of(video) if not speech.kept_file(folder, voice.id, t)), None
            )
            if text is None:
                if self._first == (video.id, voice.id):
                    self._first = None
                continue
            if disk.missing(folder.parent, SPARE_BYTES):
                return False
            try:
                speech.say_scene(engine, voice, text, folder, self._closing.is_set)
            except (VoiceError, ffmpeg.FFmpegError, OSError) as exc:
                log.warning("A voice of %s failed (%s).", engine.id, type(exc).__name__)
                self._resting[engine.id] = time.monotonic() + REST_S
                self._first = None
            return True
        self._first = None
        return False

    def _wanted(self) -> Iterator[tuple[Creation, Video, Voice, LocalVoices]]:
        """Everything that could be read, in order."""
        finished = [
            (creation, video)
            for creation in creation_store.list_all()
            for video in reversed(creation.videos)
            if video.status == "done" and video.story
        ]
        if first := self._first:  # which can change while this goes on
            for creation, video in finished:
                for voice, engine in _in_order(creation, video):
                    if (video.id, voice.id) == first:
                        yield creation, video, voice, engine
        used = 0
        for creation, video in finished:
            folder = folder_of(creation, video)
            used += _size(folder)
            if used > LIMIT_BYTES:
                # This one and all older ones do without.
                _clear(creation, video)
                continue
            for voice, engine in _in_order(creation, video):
                yield creation, video, voice, engine


def _in_order(creation: Creation, video: Video) -> list[tuple[Voice, LocalVoices]]:
    """The voice in use, the set of the recommended voice, and then the other sets."""
    now = voice_of(creation, video)
    mine = now.id if isinstance(now, ComputerVoice) else ""
    best = set_of(recommended_for(creation, video).id)
    found = [
        (voice, engine)
        for engine in SETS
        if usable(engine)
        for voice in engine.voices()
        if voice.language == creation.plan.language
    ]
    return sorted(found, key=lambda pair: (pair[0].id != mine, pair[1] is not best))


def folder_of(creation: Creation, video: Video) -> Path:
    return project.folder_of(creation.id) / video.id


def texts_of(video: Video) -> list[str]:
    return [scene.text for scene in video.story.scenes] if video.story else []


def is_ready(creation: Creation, video: Video, voice_id: str) -> bool:
    """Whether this voice has read the whole story as it is now."""
    texts = texts_of(video)
    return bool(texts) and speech.is_said(folder_of(creation, video), voice_id, texts)


def _size(folder: Path) -> int:
    size = 0
    for file in folder.glob("voice-*"):
        with contextlib.suppress(OSError):
            size += file.stat().st_size
    return size


def _kept_voices(creation: Creation, video: Video) -> list[str]:
    """Of these the video needs the sound: the one in use, and the one that undo brings back."""
    both = (voice_of(creation, video), video.voice_before)
    return [voice.id for voice in both if isinstance(voice, ComputerVoice)]


def _clear(creation: Creation, video: Video) -> None:
    folder = folder_of(creation, video)
    kept = tuple(speech.prefix_of(voice) for voice in _kept_voices(creation, video))
    for file in folder.glob("voice-*-*.*"):
        if not file.name.startswith(kept):
            file.unlink(missing_ok=True)


def remove_old() -> None:
    """At start-up: what voices said of sentences that the user changed since."""
    for creation in creation_store.list_all():
        for video in creation.videos:
            folder = folder_of(creation, video)
            if not video.story or not folder.is_dir():
                continue
            kept = tuple(speech.prefix_of(voice) for voice in _kept_voices(creation, video))
            current = {
                speech.sound_file(folder, voice.id, text).stem
                for voice in registry.voices(creation.plan.language)
                if set_of(voice.id)
                for text in texts_of(video)
            }
            for file in folder.glob("voice-*-*.*"):
                if file.stem not in current and not file.name.startswith(kept):
                    file.unlink(missing_ok=True)


#: Process-wide.
readings = Readings()
