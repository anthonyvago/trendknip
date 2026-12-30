"""Shot boundary detection.

The crop path is computed per shot and never interpolated across a cut. Panning
through an edit is the most obvious sign that a clip was reframed automatically.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .. import ffmpeg

#: ffmpeg's change score that counts as a cut, on RGB images. Fast camera movement
#: stays around 5, and a cut between two similar pictures scores about 11. In the usual
#: YUV a cut between colours of the same brightness would go unnoticed.
CUT_THRESHOLD = 8

#: A cut this close to another one is ignored. A sub-second shot isn't worth its own
#: framing decision, and re-framing across one looks frantic.
MIN_SHOT_S = 0.8

_CUT = re.compile(r"lavfi\.scd\.time: ([\d.]+)")


@dataclass
class Shot:
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def detect_shots(
    video: Path,
    *,
    start_s: float,
    end_s: float,
    cancelled: Callable[[], bool] | None = None,
) -> list[Shot]:
    """Split ``[start_s, end_s)`` into shots, in seconds since ``start_s``.

    Cuts carry the timestamp of the first frame of the new shot, seen through the same
    seeking as the export. One frame off would show as a flash of the wrong framing.
    """
    log = ffmpeg.run(
        [
            *("-ss", f"{start_s:.4f}", "-t", f"{end_s - start_s:.4f}", "-i", str(video)),
            *(
                "-map",
                ffmpeg.MAIN_PICTURE,
                "-vf",
                f"scale=640:-2,format=rgb24,scdet=threshold={CUT_THRESHOLD}",
            ),
            *("-f", "null", "-"),
        ],
        cancelled=cancelled,
        log_level="info",
    )
    return split_at_cuts(sorted(float(time) for time in _CUT.findall(log)), end_s - start_s)


def split_at_cuts(cuts: list[float], duration_s: float) -> list[Shot]:
    """Divide a clip at its cuts. Of cuts close together only the first one counts."""
    edges = [0.0]
    for cut in cuts:
        if cut - edges[-1] >= MIN_SHOT_S and duration_s - cut >= MIN_SHOT_S:
            edges.append(cut)
    edges.append(duration_s)
    return [Shot(a, b) for a, b in zip(edges, edges[1:], strict=False)]
