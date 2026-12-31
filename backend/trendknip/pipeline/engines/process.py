"""Runs the speech recognition in a process of its own.

A batch takes a while and cannot be interrupted, but a process can be ended. A crash of a
driver, or too little memory, then does not end the app either.
"""

from __future__ import annotations

import json
import queue
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from ...errors import JobCancelled
from ..transcript import Segment, Transcript, Word

WORKER = Path(__file__).with_name("worker.py")
POLL_S = 0.2

#: Seconds of work per second of speech, until the first batch has shown it.
FIRST_GUESS = 0.5
#: Between two batches the bar goes on by the clock, but never quite to the next one.
MOST_OF_BATCH = 0.95
REPORT_EVERY_S = 1.0


@dataclass(frozen=True)
class Order:
    audio: Path
    model: Path
    device: str
    compute_type: str
    #: How many pieces to do at once.
    batch: int = 1


@dataclass
class Hearing:
    """What was heard so far. After an error, the next attempt goes on from here."""

    transcript: Transcript
    until_s: float = 0.0


class Stopped(RuntimeError):
    """The process ended without an answer."""

    def __init__(self, code: int, last_line: str) -> None:
        super().__init__(f"code {code}. {last_line}".strip())
        # A system that runs out of memory ends the process without a word.
        without_a_word = code < 0 and not last_line
        told = ("memory", "bad_alloc", "bad allocation")
        self.out_of_memory = without_a_word or any(word in last_line.lower() for word in told)


def run(
    order: Order,
    hearing: Hearing,
    on_progress: Callable[[float], None],
    cancelled: Callable[[], bool],
    *,
    on_ready: Callable[[], None] = lambda: None,
) -> Transcript:
    """Hear the rest of the recording, and return all of it.

    ``on_ready`` is called when the model is loaded.
    """
    # -I ignores the user's Python settings, -B adds nothing to the signed app.
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(WORKER)]
    command += [str(order.audio), str(order.model), order.device, order.compute_type]
    command += [str(order.batch), hearing.transcript.language, str(hearing.until_s)]
    # A file for errors: a pipe that nobody reads would block the process when full.
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors
        )
        assert process.stdout is not None
        progress = _Progress(on_progress)
        try:
            for event in _events(process.stdout, cancelled, progress.tick):
                if "language" in event:
                    hearing.transcript.language = event["language"]
                    on_ready()
                elif "start" in event:
                    progress.begin(**event["start"])
                elif "heard" in event:
                    _add(hearing, **event["heard"])
                    progress.end()
                else:
                    return hearing.transcript
            code = process.wait()
        finally:
            process.kill()
            process.wait()
        errors.seek(0)
        lines = errors.read().decode("utf-8", errors="replace").strip().splitlines()
    raise Stopped(code, lines[-1] if lines else "")


def _add(
    hearing: Hearing, words: list[dict[str, Any]], segments: list[dict[str, Any]], until_s: float
) -> None:
    done = hearing.transcript
    before = len(done.words)
    done.words += [Word(**word) for word in words]
    for item in segments:
        segment = Segment(**item)
        segment.first_word += before
        segment.last_word += before
        done.segments.append(segment)
    hearing.until_s = until_s


class _Progress:
    """Moves on during a batch, which can take half a minute on a slow computer."""

    def __init__(self, report: Callable[[float], None]) -> None:
        self._report = report
        self._pace = FIRST_GUESS
        self._from = self._to = self._shown = 0.0
        self._speech_s = 0.0
        self._started: float | None = None
        self._reported = 0.0

    def begin(self, fraction: float, until: float, speech_s: float) -> None:
        self._from, self._to, self._speech_s = fraction, until, speech_s
        self._started = time.monotonic()

    def end(self) -> None:
        if self._started is not None and self._speech_s > 0:
            self._pace = (time.monotonic() - self._started) / self._speech_s
        self._started = None
        self._show(self._to)

    def tick(self) -> None:
        now = time.monotonic()
        if self._started is None or now - self._reported < REPORT_EVERY_S:
            return
        expected = max(self._speech_s * self._pace, POLL_S)
        share = min((now - self._started) / expected, 1.0) * MOST_OF_BATCH
        self._show(self._from + (self._to - self._from) * share)

    def _show(self, fraction: float) -> None:
        self._reported = time.monotonic()
        # Going on after an error starts at the same place, and never goes back.
        self._shown = max(self._shown, fraction)
        self._report(self._shown)


def _events(
    pipe: IO[bytes], cancelled: Callable[[], bool], tick: Callable[[], None]
) -> Iterator[dict[str, Any]]:
    lines: queue.Queue[bytes] = queue.Queue()

    def read() -> None:
        with pipe:
            for line in pipe:
                lines.put(line)
        lines.put(b"")

    threading.Thread(target=read, daemon=True).start()
    while True:
        if cancelled():
            raise JobCancelled("Transcription cancelled.")
        tick()
        try:
            line = lines.get(timeout=POLL_S)
        except queue.Empty:
            continue
        if not line:
            return
        yield json.loads(line)
