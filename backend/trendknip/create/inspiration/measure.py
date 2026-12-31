"""What can be seen of a picture or video without an AI: colours, light, and detail.

Works on a few dozen small pictures. What does not belong to the scene is left out first:
black bars, the empty parts of an app around a screenshot, and things that stand still
while everything else moves, such as a watermark or the buttons of a game.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

#: How many cells a picture is divided in, for finding empty edges.
CELLS = 24
#: Leaving out more than this says that the rule does not fit the picture.
MOST_LEFT_OUT = 0.8

#: Every colour is put in one of these groups first.
GROUPS = 14
#: Two colours closer than this have the same name for a person. In OKLab.
SAME_COLOUR = 0.09

#: How far around the lines of a watermark or button it still belongs to it, in pixels.
AROUND = 3

ACCENTS = 5
#: From here a person calls something coloured instead of grey.
COLOURED = 0.045


@dataclass(frozen=True)
class Measured:
    """Colours as three numbers from 0 to 1, and the rest from 0 to 1 as well."""

    sky: np.ndarray
    horizon: np.ndarray
    ground: np.ndarray
    light: np.ndarray
    accents: list[np.ndarray]
    brightness: float
    contrast: float
    #: How far the colours are from grey.
    colourful: float
    #: How much there is to see.
    detail: float
    #: From -1, cold, to 1, warm.
    warmth: float


def measure(pictures: Sequence[np.ndarray]) -> Measured:
    """``pictures`` are RGB, all of one example, and at least one."""
    pictures = _without_cards(pictures)
    masks = _belongs(pictures)
    colours, heights, weights, details = [], [], [], []
    for picture, mask in zip(pictures, masks, strict=True):
        rows = np.broadcast_to(_heights(mask)[:, None], mask.shape)
        colours.append(oklab(picture[mask] / 255.0))
        heights.append(rows[mask])
        # Every picture counts the same, whatever is left of it.
        weights.append(np.full(int(mask.sum()), 1 / max(1, int(mask.sum()))))
        details.append(_detail(picture, mask))
    lab, height, weight = np.concatenate(colours), np.concatenate(heights), np.concatenate(weights)

    chroma = np.hypot(lab[:, 1], lab[:, 2])
    # Shadows and burnt out windows are everywhere. A colour next to them says more.
    telling = weight * np.clip(0.3 + 9 * chroma, 0, 1)
    sky = _usual(lab, telling * (height < 0.25))
    horizon = _usual(lab, telling * ((height > 0.3) & (height < 0.55)))
    ground = _usual(lab, telling * (height > 0.78))
    lightness = lab[:, 0]
    light = _usual(lab, weight * (lightness >= np.quantile(lightness, 0.95)))
    low, high = np.quantile(lightness, [0.08, 0.92])
    accents = _accents(_groups(lab, weight), (sky, horizon, ground))
    warm = np.average(lab[:, 2] + 0.5 * lab[:, 1], weights=weight)
    return Measured(
        sky=to_rgb(sky),
        horizon=to_rgb(horizon),
        ground=to_rgb(ground),
        light=to_rgb(light),
        accents=[to_rgb(value) for value in accents],
        brightness=float(np.average(lightness, weights=weight)),
        contrast=float(min(1.0, (high - low) / 0.75)),
        colourful=float(min(1.0, np.average(chroma, weights=weight) / 0.16)),
        detail=float(np.mean(details)),
        warmth=float(np.clip(warm / 0.1, -1, 1)),
    )


# --------------------------------------------------------------------------
# What belongs to the scene
# --------------------------------------------------------------------------


def _without_cards(pictures: Sequence[np.ndarray]) -> Sequence[np.ndarray]:
    """Leave out titles and black moments, unless there is nothing else."""

    def is_card(picture: np.ndarray) -> bool:
        light, dark = picture.min(axis=2) > 240, picture.max(axis=2) < 16
        return bool(max(light.mean(), dark.mean()) > 0.65)

    scenes = [picture for picture in pictures if not is_card(picture)]
    return scenes or pictures


def _belongs(pictures: Sequence[np.ndarray]) -> list[np.ndarray]:
    stands_still = _overlay(pictures)
    masks = []
    for picture in pictures:
        mask = ~_empty_edges(picture)
        if stands_still is not None:
            mask &= ~stands_still
        if mask.mean() < 1 - MOST_LEFT_OUT:
            mask = np.ones(picture.shape[:2], bool)
        masks.append(mask)
    return masks


def _empty_edges(picture: np.ndarray) -> np.ndarray:
    """Even black or white rows and columns at the edge: bars, or the page of an app."""
    height, width = picture.shape[:2]
    rows = np.linspace(0, height, min(CELLS, height) + 1).astype(int)
    columns = np.linspace(0, width, min(CELLS, width) + 1).astype(int)
    empty = np.zeros((len(rows) - 1, len(columns) - 1), bool)
    for y, (top, bottom) in enumerate(zip(rows, rows[1:], strict=False)):
        for x, (left, right) in enumerate(zip(columns, columns[1:], strict=False)):
            cell = picture[top:bottom, left:right].reshape(-1, 3).astype(float)
            middle = np.median(cell, axis=0)
            same = (np.abs(cell - middle).max(axis=1) < 10).mean()
            grey = middle.max() - middle.min() < 14
            empty[y, x] = same > 0.75 and grey and (middle.max() < 45 or middle.min() > 225)
    mask = np.zeros((height, width), bool)
    # Whole rows and columns only: a white cloud at the edge is part of the scene.
    for cells, edges, sideways in ((empty, rows, False), (empty.T, columns, True)):
        for order in (range(len(cells)), range(len(cells) - 1, -1, -1)):
            for line in order:
                if cells[line].mean() < 0.8:
                    break
                part = slice(edges[line], edges[line + 1])
                if sideways:
                    mask[:, part] = True
                else:
                    mask[part] = True
    return mask


def _overlay(pictures: Sequence[np.ndarray]) -> np.ndarray | None:
    """What stays exactly the same while the rest of the picture changes."""
    if len(pictures) < 6:
        return None
    grey = np.stack([picture.mean(axis=2) for picture in pictures])
    usual = np.median(grey, axis=0)
    changes = np.median(np.abs(grey - usual), axis=0)
    if np.median(changes) < 8:
        return None  # nothing moves, so standing still says nothing
    # Only what has a shape. A plain wall or shirt looks the same when it moves.
    drawn = np.zeros(usual.shape, bool)
    drawn[:-1] |= np.abs(np.diff(usual, axis=0)) > 24
    drawn[:, :-1] |= np.abs(np.diff(usual, axis=1)) > 24
    still: np.ndarray = drawn & (changes < 3)
    for _ in range(AROUND):
        still = still | np.roll(still, 1, 0) | np.roll(still, -1, 0)
        still = still | np.roll(still, 1, 1) | np.roll(still, -1, 1)
    return still


def _heights(mask: np.ndarray) -> np.ndarray:
    """For every row, from 0 at the top of the scene to 1 at the bottom."""
    rows = np.flatnonzero(mask.any(axis=1))
    if not len(rows):
        return np.linspace(0, 1, len(mask))
    first, last = rows[0], max(rows[-1], rows[0] + 1)
    heights: np.ndarray = (np.arange(len(mask)) - first) / (last - first)
    return heights


def _detail(picture: np.ndarray, mask: np.ndarray) -> float:
    grey = picture.mean(axis=2)
    edges = np.abs(np.diff(grey, axis=1))[:-1] + np.abs(np.diff(grey, axis=0))[:, :-1]
    inside = edges[mask[:-1, :-1]]
    return float(min(1.0, (inside > 24).mean() / 0.35)) if inside.size else 0.0


# --------------------------------------------------------------------------
# Colours
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class _Group:
    colour: np.ndarray
    share: float


def _groups(lab: np.ndarray, weight: np.ndarray) -> list[_Group]:
    """K-means, with the same start every time. Similar groups become one."""
    if len(lab) > 40_000:
        chosen = np.random.default_rng(1).choice(len(lab), 40_000, replace=False)
        lab, weight = lab[chosen], weight[chosen]
    # A small red hat says more than another piece of grey wall.
    pull = weight * (1 + 12 * np.hypot(lab[:, 1], lab[:, 2]))
    centres = [lab[int(np.argmax(pull))]]
    distance = ((lab - centres[0]) ** 2).sum(axis=1)
    for _ in range(GROUPS - 1):
        centres.append(lab[int(np.argmax(distance * np.sqrt(pull)))])
        distance = np.minimum(distance, ((lab - centres[-1]) ** 2).sum(axis=1))
    middle = np.stack(centres)

    def nearest() -> np.ndarray:
        found: np.ndarray = ((lab[:, None] - middle[None]) ** 2).sum(axis=2).argmin(axis=1)
        return found

    for _ in range(12):
        group = nearest()
        for index in range(GROUPS):
            if (own := group == index).any():
                middle[index] = np.average(lab[own], axis=0, weights=pull[own])
    group, total = nearest(), weight.sum()
    found = [
        _Group(middle[index], float(weight[own].sum() / total))
        for index in range(GROUPS)
        if (own := group == index).any()
    ]
    merged: list[_Group] = []
    for one in sorted(found, key=lambda one: -one.share):
        for index, other in enumerate(merged):
            if _distance(one.colour, other.colour) < SAME_COLOUR:
                merged[index] = _Group(other.colour, other.share + one.share)
                break
        else:
            merged.append(one)
    return merged


def _accents(groups: list[_Group], roles: Sequence[np.ndarray]) -> list[np.ndarray]:
    """The colours that stand out: clear ones first, and different from each other."""

    def strength(group: _Group) -> float:
        clear = max(0.0, _chroma(group.colour) - COLOURED / 2)
        # People are in most videos, and nobody would name their skin as a colour of it.
        return float(
            min(group.share, 0.12) ** 0.45 * clear * (0.35 if _is_skin(group.colour) else 1)
        )

    chosen: list[np.ndarray] = []
    # First what the sky and the ground do not have already.
    for taken in (roles, ()):
        for group in sorted(groups, key=strength, reverse=True):
            clear = _chroma(group.colour) > COLOURED and group.share > 0.002
            others = [*chosen, *taken]
            apart = all(_distance(group.colour, other) > 1.4 * SAME_COLOUR for other in others)
            if clear and apart and len(chosen) < ACCENTS:
                chosen.append(group.colour)
        if len(chosen) >= 2:
            return chosen
    # A black and white picture has shades instead of colours.
    for group in groups:
        if len(chosen) < 2 and all(_distance(group.colour, o) > SAME_COLOUR for o in chosen):
            chosen.append(group.colour)
    return chosen


def _distance(one: np.ndarray, other: np.ndarray) -> float:
    return float(np.linalg.norm(one - other))


def _chroma(colour: np.ndarray) -> float:
    return float(np.hypot(colour[1], colour[2]))


def _is_skin(colour: np.ndarray) -> bool:
    hue = np.degrees(np.arctan2(colour[2], colour[1]))
    return bool(0.35 < colour[0] < 0.9 and 30 < hue < 75 and 0.03 < _chroma(colour) < 0.13)


def _usual(lab: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """The colour that is there most. An average of blue and green is neither."""
    if weight.sum() <= 0:
        weight = np.ones(len(lab))
    lab, weight = lab[weight > 0], weight[weight > 0]
    _, place = np.unique(np.floor(lab / 0.06).astype(int), axis=0, return_inverse=True)
    own = place.ravel() == int(np.argmax(np.bincount(place.ravel(), weights=weight)))
    centre = np.average(lab[own], axis=0, weights=weight[own])
    near = np.linalg.norm(lab - centre, axis=1) < 0.06
    result: np.ndarray = np.average(lab[near], axis=0, weights=weight[near])
    return result


# OKLab by Björn Ottosson, in which equal steps look equal:
# https://bottosson.github.io/posts/oklab/ (public domain).
_TO_LMS = np.array(
    [
        [0.4122214708, 0.5363325363, 0.0514459929],
        [0.2119034982, 0.6806995451, 0.1073969566],
        [0.0883024619, 0.2817188376, 0.6299787005],
    ]
)
_TO_LAB = np.array(
    [
        [0.2104542553, 0.7936177850, -0.0040720468],
        [1.9779984951, -2.4285922050, 0.4505937099],
        [0.0259040371, 0.7827717662, -0.8086757660],
    ]
)


def oklab(rgb: np.ndarray) -> np.ndarray:
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    result: np.ndarray = np.cbrt(linear @ _TO_LMS.T) @ _TO_LAB.T
    return result


def to_rgb(lab: np.ndarray) -> np.ndarray:
    linear = np.linalg.solve(_TO_LMS, np.linalg.solve(_TO_LAB, lab) ** 3).clip(0, 1)
    result: np.ndarray = np.where(
        linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055
    )
    return result
