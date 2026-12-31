"""Prepare stage — normalise media into what later stages expect.

Produces a 16 kHz mono WAV (what Whisper wants) and a silence map, used later to
place clip boundaries in audio troughs rather than mid-breath.
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..files import atomic_path
from . import ffmpeg

#: Whisper resamples to 16 kHz mono internally; doing it once up front avoids
#: repeating the work on every model invocation.
AUDIO_SAMPLE_RATE = 16_000
AUDIO_BYTES_PER_S = 2 * AUDIO_SAMPLE_RATE


@dataclass
class Silence:
    start: float
    end: float

    @property
    def midpoint(self) -> float:
        return (self.start + self.end) / 2

    @property
    def duration(self) -> float:
        return self.end - self.start


def extract_audio(
    source: Path,
    destination: Path,
    *,
    duration_s: float | None = None,
    on_progress: Callable[[float], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Extract mono 16 kHz PCM WAV from any input."""
    with atomic_path(destination) as temporary:
        ffmpeg.run(
            [
                "-i",
                str(source),
                "-map",
                f"0:{ffmpeg.probe(source).audio_index}",
                # An audio track that starts later than the video would otherwise
                # shift every word, and with it every caption.
                "-af",
                "aresample=async=1:first_pts=0",
                "-ac",
                "1",
                "-ar",
                str(AUDIO_SAMPLE_RATE),
                "-c:a",
                "pcm_s16le",
                str(temporary),
            ],
            total_duration_s=duration_s,
            on_progress=on_progress,
            cancelled=cancelled,
        )
    return destination


_SILENCE_EDGE = re.compile(r"^lavfi\.silence_(start|end)=(-?[\d.]+)$", re.MULTILINE)


def detect_silences(
    audio: Path,
    *,
    duration_s: float,
    noise_db: float = -32.0,
    min_duration_s: float = 0.20,
    cancelled: Callable[[], bool] | None = None,
) -> list[Silence]:
    """Find silent spans using ffmpeg's ``silencedetect``.

    Clip boundaries land far better inside these than at a fixed offset from a
    sentence end: a fixed pad clips breaths and plosives, while a trough is
    where a human editor would cut.

    Preconditions:
        audio is a decodable audio file; video inputs work but waste decode time.
    """
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "silences.log"
        ffmpeg.run(
            [
                "-i",
                str(audio.resolve()),
                "-af",
                # A bare name from the working directory: a full path would need
                # escaping inside a filter.
                f"silencedetect=noise={noise_db}dB:d={min_duration_s},"
                f"ametadata=mode=print:file={report.name}",
                "-f",
                "null",
                "-",
            ],
            cwd=report.parent,
            cancelled=cancelled,
        )
        edges = _SILENCE_EDGE.findall(report.read_text(encoding="utf-8"))

    silences: list[Silence] = []
    start = 0.0
    is_silent = False
    for edge, value in edges:
        if edge == "start":
            start, is_silent = max(0.0, float(value)), True
        elif is_silent:
            silences.append(Silence(start, float(value)))
            is_silent = False
    if is_silent:  # ffmpeg does not report the end of a silence that lasts until the end
        silences.append(Silence(start, max(start, duration_s)))
    return silences
