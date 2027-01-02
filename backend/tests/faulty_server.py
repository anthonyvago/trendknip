"""The real server, with the slow parts replaced and one part that can hang.

``TK_CALLS`` names a file that lists which work was done, one word per line.
``TK_HANG_AT`` is one of those words: that work leaves something half finished
and never returns, so a test can stop the process at exactly that point. With
``crash`` the transcription takes the process down, like a fault in native code.
``TK_CRASH_JOBS`` names a file with jobs whose transcription does that. The sound of all
other jobs then takes as long as it plays with ``TK_HANG_AT=slow-audio``.
"""

from __future__ import annotations

import os
import signal
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from spoken import strong_words

from trendknip import files, models, server
from trendknip.pipeline import ffmpeg, framing
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.reframe import CropPath
from trendknip.pipeline.transcript import Transcript

CALLS = Path(os.environ["TK_CALLS"])
HANG_AT = os.environ.get("TK_HANG_AT")


CRASH_JOBS = os.environ.get("TK_CRASH_JOBS")


def is_bad(file: str | Path) -> bool:
    """Whether this file belongs to a job that brings the app down."""
    if CRASH_JOBS is None:
        return False
    while not Path(CRASH_JOBS).exists():
        time.sleep(0.01)
    return Path(file).parent.name in Path(CRASH_JOBS).read_text()


def record(name: str) -> None:
    with CALLS.open("a") as handle:
        handle.write(f"{name}\n")


def hang() -> None:
    while True:
        time.sleep(1)


run_ffmpeg = ffmpeg.run


def fake_ffmpeg(args: list[str], **options: Any) -> Any:
    if not args[-1].endswith("audio.wav"):
        return run_ffmpeg(args, **options)
    record("audio")
    if HANG_AT == "audio":
        Path(args[-1]).write_bytes(b"RIFF half a file")
        hang()
    if HANG_AT == "slow-audio" and not is_bad(args[-1]):
        args = ["-re", *args]  # as fast as it plays, so there is time to cancel
    return run_ffmpeg(args, **options)


def fake_transcribe(
    _engine: Any, audio: Path, *_: Any, on_progress: Callable[[float], None], **__: Any
) -> Transcript:
    record("transcribe")
    on_progress(0.5)
    if HANG_AT == "transcribe":
        hang()
    if HANG_AT == "crash" or is_bad(audio):
        os.kill(os.getpid(), signal.SIGSEGV)
        hang()  # the signal can take a moment to arrive, and nothing may happen until then
    return Transcript(words=strong_words(60), language="nl", model="small")


flush = os.fsync


def fake_fsync(descriptor: int) -> None:
    """Runs while a JSON result has its temporary name."""
    name = Path(f"/proc/self/fd/{descriptor}").resolve().name
    if name.endswith("transcript.json"):
        record("write")
        if HANG_AT == "write":
            os.truncate(descriptor, 100)
            hang()
    flush(descriptor)


def fake_framing(*_: Any, **__: Any) -> CropPath:
    record("reframe")
    if HANG_AT == "reframe":
        hang()
    return CropPath(source_width=128, source_height=72)


ffmpeg.run = fake_ffmpeg
FasterWhisperEngine.transcribe = fake_transcribe  # type: ignore[method-assign]
framing.crop_path_for = fake_framing  # type: ignore[assignment]
files.os.fsync = fake_fsync  # type: ignore[attr-defined]
models.is_installed = lambda _: True
models.ensure = lambda model_id, **_: Path(model_id)  # type: ignore[assignment]

server.main()
