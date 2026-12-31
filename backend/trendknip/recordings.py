"""Recordings of the user's own voice (SPECIFICATION.md, 8.6).

A recording belongs to an analysis and lives in its work folder, so it goes away with the
project. It never leaves the computer, except as part of an exported clip. The text is
written down here as well, by the same speech recognition as for the video.

``<id>.wav`` holds the sound, as loud as an exported clip and without the silence around
it. ``<id>.json`` holds the words, and is written last: without it there is no recording.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import shutil
import threading
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np

from . import config, files, paths
from .db import store
from .db.models import new_id
from .errors import JobCancelled, JobError, describe
from .importers.files import ACCEPTED_FORMATS
from .pipeline import ffmpeg, loudness, prepare, transcribe
from .pipeline.transcript import Word

log = logging.getLogger(__name__)

MAX_S = 120
MIN_S = 0.5
#: Larger files are refused before reading them.
MAX_BYTES = 500_000_000

#: Softer than the loud parts by this much counts as silence.
SILENCE_DB = 30
#: Softer than this is only noise, also when it is the loudest there is.
NOISE_DB = -55
#: What stays of the silence before and after.
BEFORE_S, AFTER_S = 0.1, 0.25
_WINDOW_S = 0.02

#: How long a recording that no clip uses stays at least.
KEEP_UNUSED_S = 24 * 3600

_ID = re.compile(r"[0-9a-f]{16}")

_working = 0
_counting = threading.Lock()
_closing = threading.Event()


class BadRecording(ValueError):
    """``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Recording:
    id: str
    duration_s: float
    #: In the time of the recording.
    words: list[Word] = field(default_factory=list)
    #: Why the words are missing: an error code of the transcription.
    words_error: str | None = None


def _folder(job_id: str) -> Path:
    return paths.job_work_dir(job_id) / "voice"


def sound_of(job_id: str, recording_id: str) -> Path | None:
    if not _ID.fullmatch(recording_id):
        return None
    file = _folder(job_id) / f"{recording_id}.wav"
    return file if file.is_file() else None


def get(job_id: str, recording_id: str) -> Recording | None:
    sound = sound_of(job_id, recording_id)
    if sound is None:
        return None
    try:
        data: dict[str, Any] = json.loads(sound.with_suffix(".json").read_text(encoding="utf-8"))
        return Recording(**{**data, "words": [Word(**word) for word in data["words"]]})
    except (OSError, ValueError, KeyError, TypeError):
        return None


def list_for_job(job_id: str) -> list[Recording]:
    found = (get(job_id, file.stem) for file in sorted(_folder(job_id).glob("*.wav")))
    return [recording for recording in found if recording]


def is_working() -> bool:
    return _working > 0


def start() -> None:
    _closing.clear()


def stop() -> None:
    """The app closes: end the transcription of a recording."""
    _closing.set()


def add(job_id: str, file: Path) -> Recording:
    """Keep a copy of a recording, and write down what is said in it.

    Raises :class:`BadRecording`, or :class:`JobCancelled` when the app closes. When only
    the transcription fails there is a recording without words.
    """
    with _counted():
        recording_id = new_id()
        sound = _folder(job_id) / f"{recording_id}.wav"
        duration_s = _store_sound(file, sound)
        return _write_down(sound, Recording(recording_id, duration_s))


def transcribe_again(job_id: str, recording: Recording) -> Recording:
    """Gives a new recording, so an export without the words no longer matches the clip."""
    sound = sound_of(job_id, recording.id)
    if sound is None:
        raise BadRecording("media_missing", "The recording is gone.")
    with _counted():
        copy = sound.with_name(f"{new_id()}.wav")
        with files.atomic_path(copy) as temporary:
            shutil.copyfile(sound, temporary)
        return _write_down(copy, replace(recording, id=copy.stem))


@contextlib.contextmanager
def _counted() -> Iterator[None]:
    global _working
    with _counting:
        _working += 1
    try:
        yield
    finally:
        with _counting:
            _working -= 1


@contextlib.contextmanager
def workspace() -> Iterator[Path]:
    """A folder for a moment. After a crash, the clean-up of jobs finds it."""
    folder = paths.job_work_dir(new_id())
    folder.mkdir(parents=True)
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _write_down(sound: Path, recording: Recording) -> Recording:
    words: list[Word] = []
    error = None
    try:
        found = _transcribe(sound)
        words = [word for word in found if word.start < recording.duration_s]
    except JobError as exc:
        # Without speech there simply are no captions, for example with a sound effect.
        error = None if exc.code == "no_speech" else exc.code
        log.warning("No words for a recording: %s", describe(exc))
    except JobCancelled:
        raise
    except Exception as exc:
        log.warning("Writing down a recording failed: %s", describe(exc))
        error = "voice_words_failed"
    done = Recording(recording.id, recording.duration_s, words, error)
    files.write_text(sound.with_suffix(".json"), json.dumps(asdict(done), ensure_ascii=False))
    return done


def _transcribe(sound: Path) -> list[Word]:
    with workspace() as folder:
        audio = prepare.extract_audio(sound, folder / "audio.wav")
        return transcribe.transcribe(
            audio,
            config.load().whisper,
            on_progress=lambda *_: None,
            cancelled=_closing.is_set,
        ).words


def _store_sound(file: Path, destination: Path) -> float:
    if file.stat().st_size > MAX_BYTES:
        raise BadRecording("voice_too_long", "The file is too large.")
    try:
        info = ffmpeg.probe(file, formats=ACCEPTED_FORMATS)
        if not info.has_audio:
            raise BadRecording("no_audio", "The file has no sound.")
        with workspace() as folder:
            raw = folder / "sound.raw"
            ffmpeg.run(
                [
                    *("-t", str(MAX_S + 1), "-i", str(file), "-map", f"0:{info.audio_index}"),
                    *loudness.RAW,
                    str(raw),
                ],
                cancelled=_closing.is_set,
            )
            whole = np.fromfile(raw, dtype=np.float32).reshape(-1, loudness.CHANNELS)
            if len(whole) > MAX_S * loudness.SAMPLE_RATE:
                raise BadRecording("voice_too_long", f"The sound lasts more than {MAX_S} seconds.")
            sound = without_silence(whole)
            if len(sound) < MIN_S * loudness.SAMPLE_RATE:
                raise BadRecording("voice_silent", "Nothing can be heard in the recording.")
            raw.write_bytes(sound.tobytes())
            with files.atomic_path(destination) as temporary:
                loudness.level(
                    [*loudness.RAW, "-i", str(raw)],
                    "[0:a]anull",
                    temporary,
                    target_lufs=loudness.VOICE_LUFS,
                    cancelled=_closing.is_set,
                )
    except ffmpeg.Cancelled as exc:
        raise JobCancelled("The app closes.") from exc
    except ffmpeg.FFmpegError as exc:
        code = "disk_full" if exc.disk_full else "unreadable_media"
        raise BadRecording(code, "The sound cannot be read.") from exc
    return round(len(sound) / loudness.SAMPLE_RATE, 3)


def without_silence(sound: np.ndarray) -> np.ndarray:
    """Cut the silence off both ends. A short clip has no time for it."""
    window = round(_WINDOW_S * loudness.SAMPLE_RATE)
    count = len(sound) // window
    if not count:
        return sound[:0]
    parts = sound[: count * window].reshape(count, -1)
    level = 10 * np.log10(np.mean(np.square(parts, dtype=np.float64), axis=1) + 1e-12)
    loud = float(np.percentile(level, 95))
    # A few loud moments in a long silence do not reach the percentile.
    loud = max(loud, float(level.max()) - 10)
    if loud < NOISE_DB:
        return sound[:0]
    heard = np.flatnonzero(level > max(loud - SILENCE_DB, NOISE_DB))
    first = int(heard[0]) * window - round(BEFORE_S * loudness.SAMPLE_RATE)
    last = (int(heard[-1]) + 1) * window + round(AFTER_S * loudness.SAMPLE_RATE)
    return sound[max(0, first) : last]


def remove_unused() -> None:
    """Remove recordings that no clip uses. Only at start-up, because undo can need them.

    A new one can stay: after a crash the interface may still have to save its clip.
    """
    used = store.list_voice_recordings()
    limit = time.time() - KEEP_UNUSED_S
    for file in paths.work_dir().glob("*/voice/*"):
        if file.stem not in used and file.stat().st_mtime < limit:
            file.unlink(missing_ok=True)
