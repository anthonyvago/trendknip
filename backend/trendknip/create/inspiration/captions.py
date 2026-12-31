"""Where a video shows texts such as captions, without reading them.

Letters are many thin strokes next to each other: from left to right the picture goes from
light to dark and back again and again. Captions also change, and stand in the middle.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from ..look import CaptionPlace

#: How much lighter or darker a stroke is than what is next to it.
STROKE = 90
#: A line of letters has at least this many edges, and is at least this wide.
EDGES = 14
WIDTH = 0.22
#: In how many of the moments there has to be a text at the same height.
OFTEN = 0.3
#: Fewer moments say nothing.
MOMENTS = 6

#: From the top: where the middle of the text is.
_TOP, _BOTTOM = 0.36, 0.6


def place(pictures: Sequence[np.ndarray]) -> CaptionPlace | None:
    if len(pictures) < MOMENTS:
        return None
    lines = [_line(picture) for picture in pictures]
    heights = [height for height in lines if height is not None]
    if len(heights) < OFTEN * len(pictures):
        return None
    middle = float(np.median(heights))
    if np.mean([abs(height - middle) < 0.12 for height in heights]) < 0.6:
        return None  # texts everywhere, such as signs in a street
    return "top" if middle < _TOP else "middle" if middle < _BOTTOM else "bottom"


def _line(picture: np.ndarray) -> float | None:
    """The height of the clearest line of letters, from 0 at the top to 1."""
    height, width = picture.shape[:2]
    light = picture.astype(int).max(axis=2)
    steps = np.abs(np.diff(light, axis=1)) > STROKE
    # White letters, or letters of one bright colour, with something dark around them.
    bright = light > 200
    steps &= bright[:, 1:] | bright[:, :-1]
    band = max(3, height // 45)
    summed = np.cumsum(np.vstack([np.zeros((1, width - 1), int), steps]), axis=0)
    rows = (summed[band:] - summed[:-band]) / band  # how often every column has an edge
    columns = rows > 0.34
    edges = columns.sum(axis=1)
    best: float | None = None
    most = 0
    for row in np.flatnonzero(edges >= EDGES):
        places = np.flatnonzero(columns[row])
        # The middle half of the edges: something else at the side does not count along.
        left, right = np.percentile(places, [5, 95]) / width
        centred = abs((left + right) / 2 - 0.5) < 0.1
        if centred and right - left > WIDTH and edges[row] > most:
            best, most = (row + band / 2) / height, int(edges[row])
    return best
