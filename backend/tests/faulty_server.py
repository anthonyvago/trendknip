"""The real server, with the slow parts replaced and one part that can hang.

``TK_CALLS`` names a file that lists which work was done, one word per line.
``TK_HANG_AT`` is one of those words: that work leaves something half finished
and never returns, so a test can stop the process at exactly that point. With
``crash`` the transcription takes the process down, like a fault in native code.
"""

from __future__ import annotations

import os
import signal
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from trendknip import files, models, server
from trendknip.pipeline import ffmpeg, framing
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.transcript import Transcript, Word

CALLS = Path(os.environ["TK_CALLS"])
HANG_AT = os.environ.get("TK_HANG_AT")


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
    if HANG_AT == "slow-audio":
        args = ["-re", *args]  # as fast as it plays, so there is time to cancel
    return run_ffmpeg(args, **options)


def fake_transcribe(*_: Any, on_progress: Callable[[float], None], **__: Any) -> Transcript:
    record("transcribe")
    on_progress(0.5)
    if HANG_AT == "transcribe":
        hang()
    if HANG_AT == "crash":
        os.kill(os.getpid(), signal.SIGSEGV)
        hang()  # the signal can take a moment to arrive, and nothing may happen until then
    words = []
    for index in range(60):
        end = index % 6 == 5
        words.append(Word(f"woord{'.' if end else ''}", index * 0.5, index * 0.5 + 0.4))
    return Transcript(words=words, language="nl", model="small")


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


def fake_framing(*_: Any, **__: Any) -> None:
    record("reframe")
    if HANG_AT == "reframe":
        hang()


ffmpeg.run = fake_ffmpeg
FasterWhisperEngine.transcribe = fake_transcribe  # type: ignore[method-assign]
framing.crop_path_for = fake_framing  # type: ignore[assignment]
files.os.fsync = fake_fsync  # type: ignore[attr-defined]
models.is_installed = lambda _: True
models.ensure = lambda model_id, **_: Path(model_id)  # type: ignore[assignment]

server.main()
