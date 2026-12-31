"""Speech recognition with whisper.cpp, on the graphics chip of a Mac with Apple Silicon."""

from __future__ import annotations

import json
import logging
import queue
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO, Any

import numpy as np

from ...config import WhisperSettings
from ...errors import JobCancelled
from ..transcript import Segment, Transcript, Word
from .faster_whisper import VAD, import_whisper, load_audio

log = logging.getLogger(__name__)

WORKER = Path(__file__).with_name("whisper_cpp_worker.py")
POLL_S = 0.2


class WhisperCppEngine:
    def __init__(self, *, allow_cpu: bool = False) -> None:
        self._options = ["--allow-cpu"] if allow_cpu else []

    def transcribe(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        *,
        on_progress: Callable[[float], None],
        cancelled: Callable[[], bool],
    ) -> Transcript:
        transcript = Transcript(source="whisper", model=settings.model)
        samples = load_audio(audio)
        speech, original_times = _only_speech(samples)
        if not speech.size:
            return transcript

        log.info("Transcribing with %s on the graphics chip.", settings.model)
        command = [
            # -I ignores the user's Python settings, -B adds nothing to the signed app.
            *(sys.executable, "-I", "-B", "-X", "utf8", str(WORKER)),
            str(model / "model.bin"),
            *("--heads", settings.model.upper().replace("-", "_")),
            *("--language", settings.language or "auto"),
            *self._options,
        ]
        result = _run(command, speech, on_progress, cancelled)
        transcript.language = result["language"]
        for words in result["segments"]:
            _add_segment(transcript, [Word(t, *original_times(s, e)) for t, s, e in words])
        return transcript


def _only_speech(
    samples: np.ndarray,
) -> tuple[np.ndarray, Callable[[float, float], tuple[float, float]]]:
    """Leave out the silences, exactly as faster-whisper does.

    Also returns what gives the original start and end of a word.
    """
    import_whisper()
    from faster_whisper.vad import SpeechTimestampsMap, VadOptions, get_speech_timestamps

    parts = get_speech_timestamps(samples, VadOptions(**VAD))
    if not parts:
        return samples[:0], lambda start, end: (start, end)
    times = SpeechTimestampsMap(parts, 16_000)

    def original(start: float, end: float) -> tuple[float, float]:
        part = times.get_chunk_index((start + end) / 2)
        return times.get_original_time(start, part), times.get_original_time(end, part)

    return np.concatenate([samples[part["start"] : part["end"]] for part in parts]), original


def _add_segment(transcript: Transcript, words: list[Word]) -> None:
    first = len(transcript.words)
    transcript.words += words
    transcript.segments.append(
        Segment(
            text=" ".join(word.text for word in words),
            start=words[0].start,
            end=words[-1].end,
            first_word=first,
            last_word=len(transcript.words) - 1,
        )
    )


def _run(
    command: list[str],
    samples: np.ndarray,
    on_progress: Callable[[float], None],
    cancelled: Callable[[], bool],
) -> dict[str, Any]:
    """Run the worker and return its last event."""
    # A file for errors: a pipe that nobody reads would block the process when full.
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors
        )
        assert process.stdin and process.stdout
        try:
            threading.Thread(target=_write, args=(process.stdin, samples), daemon=True).start()
            for event in _events(process.stdout, cancelled):
                if "segments" in event:
                    return event
                on_progress(event["progress"])
            code = process.wait()
        finally:
            process.kill()
            process.wait()
        errors.seek(0)
        last = errors.read().decode("utf-8", errors="replace").strip().splitlines()[-1:]
    raise RuntimeError(f"whisper.cpp stopped with code {code}. {' '.join(last)}")


def _write(pipe: IO[bytes], samples: np.ndarray) -> None:
    try:
        with pipe:
            pipe.write((samples * 32768).astype("<i2").tobytes())
    except OSError:
        pass  # The worker has stopped; reading from it says why.


def _events(pipe: IO[bytes], cancelled: Callable[[], bool]) -> Iterator[dict[str, Any]]:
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
        try:
            line = lines.get(timeout=POLL_S)
        except queue.Empty:
            continue
        if not line:
            return
        yield json.loads(line)
