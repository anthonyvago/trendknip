"""Take pieces out of sound without a click at the joins."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from .timeline import Timeline

CHANNELS = 2
#: On each side of a join. The breath that stays around a word is much longer.
FADE_S = 0.01


def splice(source: Path, target: Path, timeline: Timeline, rate: int) -> None:
    """Copy raw stereo sound (32-bit float) without the cuts of ``timeline``.

    ``source`` starts at the start of the clip. The sound before a join goes on a moment
    longer while the sound after it comes up, centred on the join. So every sample
    outside the fades is exactly where ``timeline`` says.
    """
    sound = np.fromfile(source, dtype=np.float32).reshape(-1, CHANNELS)
    fade = round(FADE_S * rate)
    joins = [
        (round((c.start_s - timeline.start_s) * rate), round((c.end_s - timeline.start_s) * rate))
        for c in timeline.cuts
    ]
    with target.open("wb") as output:
        for piece in _pieces(sound, joins, fade):
            output.write(piece.astype(np.float32).tobytes())


def _pieces(sound: np.ndarray, joins: Sequence[tuple[int, int]], fade: int) -> list[np.ndarray]:
    # Equal power, because background noise on both sides has nothing in common.
    turn = (np.arange(2 * fade, dtype=np.float32)[:, None] + 0.5) / (2 * fade) * (np.pi / 2)
    pieces: list[np.ndarray] = []
    position = 0
    for before, after in joins:
        if after + fade > len(sound):
            break  # the sound stops earlier than the picture
        pieces.append(sound[position : before - fade])
        ending, beginning = sound[before - fade : before + fade], sound[after - fade : after + fade]
        pieces.append(ending * np.cos(turn) + beginning * np.sin(turn))
        position = after + fade
    return [*pieces, sound[position:]]
