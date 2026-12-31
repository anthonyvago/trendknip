"""Where the logo and the title of a clip go.

The preview in the interface follows the same rules, in
``frontend/src/features/editor/branding/layout.ts``. They are described in docs/API.md;
change the three together. ``tests/data/brand_cases.json`` holds both to the same answers.

Nothing here covers a caption: the whole area that the captions of the clip use stays free.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import partial
from typing import Literal

from .caption_layout import BOX_PADDING, Box, FontMetrics, lay_out

Corner = Literal["top-left", "top-right", "bottom-left", "bottom-right"]


@dataclass(frozen=True)
class Safe:
    """Room to keep free along the edges, as fractions of the width and the height."""

    top: float
    bottom: float
    left: float
    right: float


#: Where Shorts, Reels, and TikTok put their own buttons and texts over an upright video
#: (SPECIFICATION.md, 8.5). Other shapes are not shown under buttons.
UPRIGHT = Safe(top=0.15, bottom=0.35, left=0.06, right=0.18)
PLAIN = Safe(top=0.0, bottom=0.0, left=0.0, right=0.0)

#: Fractions of the short side of the frame.
GAP = 0.02
EDGE = 0.03
#: A logo that would have to be smaller than this is left out.
MIN_LOGO = 0.03

TITLE_LINES = 3
#: Sizes to try for the title, as parts of its normal size.
TITLE_SIZES = (1.0, 0.9, 0.8, 0.7, 0.6)
#: Its normal size compared with the captions, and the limits as fractions of the height.
TITLE_SCALE = 0.8
MIN_TITLE, MAX_TITLE = 0.03, 0.07


@dataclass(frozen=True)
class LogoLook:
    #: Pixels of the picture itself.
    width: int
    height: int
    #: Longest side and distance to the free area, as fractions of the short side.
    size: float
    margin: float
    corner: Corner


@dataclass(frozen=True)
class TitlePlace:
    words: list[str]
    #: As for a caption: fractions of the frame height, the bottom of the last line.
    size: float
    position: float


@dataclass(frozen=True)
class TitleLook:
    text: str
    metrics: FontMetrics
    #: Size of the captions.
    size: float
    #: What sticks out around the text in pixels.
    edge: float


def safe_area(frame: tuple[int, int]) -> Safe:
    return UPRIGHT if frame[1] > frame[0] else PLAIN


def place_logo(look: LogoLook, frame: tuple[int, int], captions: Box | None) -> Box | None:
    width, height = frame
    short = min(frame)
    safe, gap, edge = safe_area(frame), GAP * short, EDGE * short
    margin = look.margin * short
    vertical, horizontal = look.corner.split("-")

    def rectangle(side: float, top: float | None = None) -> Box:
        scale = side / max(look.width, look.height)
        w, h = _even(look.width * scale), _even(look.height * scale)
        left = safe.left * width + margin
        if horizontal == "right":
            left = width - safe.right * width - margin - w
        if top is None:
            top = safe.top * height + margin
            if vertical == "bottom":
                top = height - safe.bottom * height - margin - h
        # Inside the picture, also with a large size and margin.
        x, y = min(max(left, 0), width - w), min(max(top, 0), height - h)
        return Box(_even(x, least=0), _even(y, least=0), w, h)

    side = look.size * short
    box = rectangle(side)
    if captions is None or not _touch(box, captions, gap):
        return box

    above = captions.y - gap - box.height
    below = captions.y + captions.height + gap
    places = [y for y in (above, below) if edge <= y <= height - edge - box.height]
    if places:
        free = (safe.top * height, height - safe.bottom * height - box.height)
        return rectangle(
            side, min(places, key=lambda y: (not free[0] <= y <= free[1], abs(y - box.y)))
        )

    room_above = captions.y - gap - edge
    room_below = height - edge - below
    room = max(room_above, room_below)
    smaller = side * room / box.height
    if smaller < MIN_LOGO * short:
        return None
    # A pixel less, because sizes are rounded.
    return rectangle(smaller * 0.98, edge if room_above >= room_below else below)


def place_title(
    look: TitleLook, frame: tuple[int, int], captions: Box | None, logo: Box | None
) -> TitlePlace | None:
    """At the top, beside the logo if it fits there, or in the first place below it with room.

    A long title gets up to three lines, then smaller letters, and then it is cut.
    """
    height = frame[1]
    gap = GAP * min(frame)
    words = look.text.split()
    if not words:
        return None
    normal = min(max(look.size * TITLE_SCALE, MIN_TITLE), MAX_TITLE)

    def fit(size: float, top: float, bottom: float, shown: list[str]) -> TitlePlace | None:
        layout = lay_out(
            shown, look.metrics, frame=frame, size=size, position=0, grow=1, edge=look.edge
        )
        padding = BOX_PADDING * layout.line_height
        room = max(look.edge, padding)
        block = layout.box.height - 2 * padding
        if len(layout.lines) > TITLE_LINES or block + 2 * room > bottom - top:
            return None
        text = Box(layout.box.x, top, layout.box.width, block + 2 * room)
        if logo and _touch(text, logo, gap):
            return None
        return TitlePlace(shown, size, 1 - (top + room + block) / height)

    for top, bottom in _free_rows(frame, [captions] if captions else [], gap):
        if place := fit(normal, top, bottom, words):
            return place
    places = list(_free_rows(frame, [box for box in (captions, logo) if box], gap))
    for top, bottom in places:
        for part in TITLE_SIZES:
            if place := fit(normal * part, top, bottom, words):
                return place
    smallest = normal * TITLE_SIZES[-1]
    for top, bottom in places:
        if place := _longest(words, partial(fit, smallest, top, bottom)):
            return place
    return None


def _longest(words: list[str], fit: Callable[[list[str]], TitlePlace | None]) -> TitlePlace | None:
    """As many words as fit, with an ellipsis. If not even one does, as many letters."""
    return _most(
        len(words), lambda count: fit([*words[: count - 1], words[count - 1] + "…"])
    ) or _most(len(words[0]), lambda count: fit([words[0][:count] + "…"]))


def _most(limit: int, fit: Callable[[int], TitlePlace | None]) -> TitlePlace | None:
    """The answer for the highest count that fits, found by halving."""
    best = None
    low, high = 1, limit
    while low <= high:
        count = (low + high) // 2
        if place := fit(count):
            best, low = place, count + 1
        else:
            high = count - 1
    return best


def _free_rows(
    frame: tuple[int, int], taken: list[Box], gap: float
) -> Iterator[tuple[float, float]]:
    """From top to bottom, where nothing else is. A title can be as wide as the frame."""
    safe, edge = safe_area(frame), EDGE * min(frame)
    top = max(safe.top * frame[1], edge)
    end = frame[1] - max(safe.bottom * frame[1], edge)
    for box in sorted(taken, key=lambda box: box.y):
        if box.y - gap > top:
            yield top, min(box.y - gap, end)
        top = max(top, box.y + box.height + gap)
    if end > top:
        yield top, end


def _touch(a: Box, b: Box, gap: float) -> bool:
    return (
        a.x < b.x + b.width + gap
        and b.x < a.x + a.width + gap
        and a.y < b.y + b.height + gap
        and b.y < a.y + a.height + gap
    )


def _even(value: float, *, least: int = 2) -> int:
    """Colours of a video come in blocks of two pixels, so anything else would shift."""
    return max(least, 2 * math.floor(value / 2 + 0.5))
