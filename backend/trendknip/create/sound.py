"""A soft sound under the voice, made here from plain tones, so it is free of rights."""

from __future__ import annotations

import hashlib
from collections.abc import Callable

import numpy as np

from .speech import RATE

#: Slow chords that never resolve or clash, as steps from the lowest note.
_CHORDS = ((0, 7, 12, 16), (-4, 3, 8, 12), (-7, 0, 5, 9), (-5, 2, 7, 11))
_CHORD_S = 6.0
_LOWEST_HZ = (98.0, 110.0, 123.5, 130.8)
#: Well below a voice at -14 LUFS.
_VOLUME = 0.012


def under(creation: str, position: int) -> Callable[[int], np.ndarray]:
    """Another key for every video of a creation."""
    digest = hashlib.sha256(f"{creation} {position}".encode()).digest()
    lowest, turn = _LOWEST_HZ[digest[0] % len(_LOWEST_HZ)], digest[1] % len(_CHORDS)

    def make(length: int) -> np.ndarray:
        times = np.arange(length, dtype=np.float64) / RATE
        result = np.zeros((length, 2), np.float32)
        for number in range(int(length / RATE / _CHORD_S) + 2):
            # Every chord comes up and goes down slowly, over its neighbours.
            middle = number * _CHORD_S
            near = np.clip(1 - np.abs(times - middle) / _CHORD_S, 0, 1)
            here = near > 0
            volume = np.sin(near[here] * np.pi / 2) ** 2 * _VOLUME
            for step in _CHORDS[(number + turn) % len(_CHORDS)]:
                tone = 2 * np.pi * lowest * 2 ** (step / 12) * times[here]
                # Slightly out of tune left and right, which sounds wide.
                result[here, 0] += (volume * np.sin(tone)).astype(np.float32)
                result[here, 1] += (volume * np.sin(tone * 1.002)).astype(np.float32)
        ends = min(length // 2, RATE)
        ramp = np.linspace(0, 1, ends, dtype=np.float32)[:, None]
        result[:ends] *= ramp
        result[length - ends :] *= ramp[::-1]
        return result

    return make
