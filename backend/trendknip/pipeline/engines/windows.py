"""Cuts a recording into the pieces that Whisper hears, of at most half a minute.

faster-whisper glues speech together and leaves out the silence between. A word at such a
seam can end up on the wrong side of it, seconds away from where it is said. Here every
piece is a stretch of the recording as it is, so a time in the piece is a time in the
recording.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

RATE = 16_000
#: What Whisper hears at once.
LONGEST_S = 30.0
#: A silence that ends a piece. A shorter one costs less than another piece would.
SILENCE_S = 3.0

#: Start and end in seconds.
Span = tuple[float, float]


def find(samples: np.ndarray) -> list[Span]:
    """The pieces with speech, in order. Whatever is left out is silent."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    options: dict[str, Any] = {
        # A breath is enough to cut at, so that the pieces can be filled well.
        "min_silence_duration_ms": 160,
        "max_speech_duration_s": LONGEST_S,
    }
    parts = get_speech_timestamps(samples, VadOptions(**options))
    return join([(part["start"] / RATE, part["end"] / RATE) for part in parts])


def join(speech: Sequence[Span]) -> list[Span]:
    """Fill every piece as far as it goes: each costs the same, however short."""
    pieces: list[Span] = []
    for start, end in speech:
        if pieces and start - pieces[-1][1] <= SILENCE_S and end - pieces[-1][0] <= LONGEST_S:
            pieces[-1] = (pieces[-1][0], end)
        else:
            pieces.append((start, end))
    return pieces
