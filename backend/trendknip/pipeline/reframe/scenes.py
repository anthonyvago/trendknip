"""Shot boundary detection.

The crop path is computed per shot and never interpolated across a cut. Panning
through an edit is the most obvious sign that a clip was reframed automatically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: ffmpeg's change score that counts as a cut, on RGB images. Fast camera movement
#: stays around 5, and a cut between two similar pictures scores about 11. In the usual
#: YUV a cut between colours of the same brightness would go unnoticed.
CUT_THRESHOLD = 8

#: Small images are enough, and take much less work.
CUT_FILTER = f"scale=320:-2,format=rgb24,scdet=threshold={CUT_THRESHOLD}"

#: Cuts closer together than this are the same one, seen twice.
SAME_CUT_S = 0.01

_CUT = re.compile(r"lavfi\.scd\.time: ([\d.]+)")


@dataclass
class Shot:
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def cuts_in(messages: str) -> list[float]:
    """The cuts that ffmpeg reported, in seconds since the start of the clip.

    Each is the time of the first frame of the new shot, seen through the same seeking as
    the export. One frame off would show as a flash of the wrong framing.
    """
    return sorted(float(time) for time in _CUT.findall(messages))


def split_at_cuts(cuts: list[float], duration_s: float) -> list[Shot]:
    """Divide a clip at its cuts.

    Short shots count too. Framing a remnant of half a second with the shot after it would
    show the wrong place in one of the two.
    """
    edges = [0.0]
    for cut in cuts:
        if cut - edges[-1] >= SAME_CUT_S and duration_s - cut >= SAME_CUT_S:
            edges.append(cut)
    edges.append(duration_s)
    return [Shot(a, b) for a, b in zip(edges, edges[1:], strict=False)]
