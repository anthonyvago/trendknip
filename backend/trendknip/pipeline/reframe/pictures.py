"""What a picture is like, without knowing what it shows: a slide, still, or fading over.

Works on the images that are read for the faces, made small, so it costs almost nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

#: Blocks in both directions of the small picture.
GRID = 24
#: Every how many pixels to look for colours and edges.
STEP = 3

#: A change of brightness between neighbours that is an edge, such as of a letter.
EDGE = 40

#: How many seconds a picture may take to fade over into another one.
FADE_S = (0.6, 1.7)
#: Difference in colour between the two, from 0 to 255. Below this nobody notices.
FADE_CHANGE = 12
#: The pictures in between are a mix of both. This much may be something else.
FADE_REST = 0.2
#: How many images before and after it to compare with, and how little those may change.
BESIDE = 2
FADE_AROUND = 0.15
#: How much of the first picture may disappear between two images. A cut is no fade.
FADE_STEP = 0.65

#: Average difference between two images during a wipe, and between the pictures.
WIPE_CHANGE = 30

#: A slide or a screen: a few even colours, often without movement.
SLIDE_COLOURS = 0.6
SLIDE_STILL = 0.4
STILL_CHANGE = 1.5
#: It only needs all of the picture when this share of the edges would be cut off.
SLIDE_LOST = 0.2


@dataclass(frozen=True)
class Picture:
    t: float
    #: Average colour per block.
    small: np.ndarray
    #: Average difference with the picture before it, from 0 to 255.
    change: float
    #: Share of the picture with one of its three commonest colours.
    even: float
    #: Number of edges per block.
    edges: np.ndarray


class Reader:
    """Turns images into pictures, one after the other."""

    def __init__(self) -> None:
        self._before: np.ndarray | None = None

    def read(self, t: float, image: np.ndarray) -> Picture:
        sample = image[::STEP, ::STEP].astype(np.int16)
        change = 255.0 if self._before is None else float(np.abs(sample - self._before).mean())
        self._before = sample

        colours = sample >> 3
        counts = np.bincount(
            (colours[..., 0] * 1024 + colours[..., 1] * 32 + colours[..., 2]).ravel()
        )
        common = np.partition(counts, -3)[-3:].sum() if counts.size > 3 else counts.sum()

        grey = sample.mean(axis=2)
        edges = np.zeros(grey.shape, dtype=np.float32)
        edges[:, 1:] = np.abs(np.diff(grey, axis=1)) > EDGE
        return Picture(
            t=t,
            small=_blocks(sample.astype(np.float32)),
            change=change,
            even=float(common) / grey.size,
            edges=_blocks(edges),
        )


def _blocks(values: np.ndarray) -> np.ndarray:
    """The average per block of the grid."""
    for axis in (0, 1):
        starts = np.linspace(0, values.shape[axis], GRID, endpoint=False).astype(int)
        sizes = np.diff([*starts, values.shape[axis]])
        shape = [1] * values.ndim
        shape[axis] = GRID
        values = np.add.reduceat(values, starts, axis=axis) / sizes.reshape(shape)
    return values


def soft_cuts(pictures: Sequence[Picture], cuts: Sequence[float]) -> list[float]:
    """Changes to another picture that are not in ``cuts``, because they take a moment."""
    found = fades(pictures, cuts)
    return sorted([*found, *_wipes(pictures, [*cuts, *found])])


def _wipes(pictures: Sequence[Picture], cuts: Sequence[float]) -> list[float]:
    """One picture pushes the other away in a few images. No person moves like that."""
    found: list[float] = []
    index = 1
    while index < len(pictures):
        last = index
        while last < len(pictures) and pictures[last].change > WIPE_CHANGE:
            last += 1
        if last > index and last < len(pictures):
            before, after = pictures[index - 1], pictures[last]
            fastest = max(pictures[index:last], key=lambda picture: picture.change)
            if float(np.abs(before.small - after.small).mean()) > WIPE_CHANGE and not any(
                before.t <= cut <= after.t for cut in cuts
            ):
                found.append(fastest.t - (after.t - before.t) / (last - index + 1) / 2)
        index = last + 1
    return found


def fades(pictures: Sequence[Picture], cuts: Sequence[float]) -> list[float]:
    """Halfway every place where one picture fades over into the next."""
    if len(pictures) < 3:
        return []
    small = np.stack([picture.small.ravel() for picture in pictures])
    times = np.array([picture.t for picture in pictures])
    found: list[tuple[float, float]] = []
    for first in range(len(pictures)):
        for last in range(first + 2, len(pictures)):
            length = times[last] - times[first]
            if length > FADE_S[1]:
                break
            if length < FADE_S[0] or any(times[first] < cut <= times[last] for cut in cuts):
                continue
            around = small[[max(first - BESIDE, 0), min(last + BESIDE, len(small) - 1)]]
            if fade := _fade(small[first : last + 1], times[first : last + 1], around):
                found.append(fade)

    chosen: list[float] = []
    # Part of a fade looks like one too, but all of it changes most.
    for _, moment in sorted(found, reverse=True):
        if all(abs(moment - other) > FADE_S[1] for other in chosen):
            chosen.append(moment)
    return sorted(chosen)


def _fade(small: np.ndarray, times: np.ndarray, around: np.ndarray) -> tuple[float, float] | None:
    """How much a fade from the first to the last picture changes, and when it is halfway.
    None when it is no fade. ``around`` are a picture before it and one after it."""
    change = small[0] - small[-1]
    size = float(np.abs(change).mean())
    if size < FADE_CHANGE:
        return None
    # How much of the first picture is left in each.
    left = (small - small[-1]) @ change / (change @ change)
    steps = -np.diff(left)
    if steps.min() < -0.05 or steps.max() > FADE_STEP or not ((left > 0.15) & (left < 0.85)).any():
        return None
    # Before and after it there is one picture. A camera that moves just goes on.
    before, after = (around - small[-1]) @ change / (change @ change)
    if abs(before - 1) > FADE_AROUND or abs(after) > FADE_AROUND:
        return None
    mixed = small[-1] + left[:, None] * change
    rest = float(np.abs(small - mixed).mean(axis=1).max()) / size
    if rest > FADE_REST:
        return None
    return size, float(np.interp(0.5, left[::-1], times[::-1]))


def is_cut_off_slide(
    pictures: Sequence[Picture], window: tuple[float, float, float, float]
) -> bool:
    """Whether a shot is a slide or a screen of which a crop would lose too much.

    ``window`` is the left, top, right, and bottom of the crop, as fractions.
    """
    if not pictures:
        return False
    still = np.mean([picture.change < STILL_CHANGE for picture in pictures[1:]] or [True])
    if np.median([picture.even for picture in pictures]) < SLIDE_COLOURS or still < SLIDE_STILL:
        return False
    edges = np.sum([picture.edges for picture in pictures], axis=0)
    centres = (np.arange(GRID) + 0.5) / GRID
    left, top, right, bottom = window
    inside = np.outer((centres > top) & (centres < bottom), (centres > left) & (centres < right))
    return bool(edges[~inside].sum() > SLIDE_LOST * max(float(edges.sum()), 1e-6))
