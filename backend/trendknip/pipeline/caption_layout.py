"""Where every word of a caption goes.

The preview in the interface follows the same rules, in
``frontend/src/features/editor/captions/layout.ts``. They are described in docs/API.md;
change the three together. The lines are chosen once per caption, with room for the
largest word, so nothing jumps while the words are spoken one by one.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

#: Space left and right of the text, as a fraction of the frame height.
SIDE_MARGIN = 0.03
#: Space around the text inside a box, as a fraction of the line height.
BOX_PADDING = 0.12
#: A long word makes its caption smaller, down to this part of the size of the style.
#: A word that does not fit then either is cut.
MIN_SIZE = 0.6

#: Widths for characters the bundled fonts lack, as a fraction of the line height. What
#: replaces them differs per computer, so both sides count with the same guess.
OTHER_WIDTH = 0.5
WIDE_WIDTH = 0.95

#: Lines are evened out only when it makes a visible difference, in pixels. Otherwise
#: rounding could make the preview choose differently.
EVEN_ENOUGH = 0.5


@dataclass(frozen=True)
class FontMetrics:
    #: Per code point, in em.
    advances: dict[int, float]
    ascent: float
    descent: float

    @property
    def line_height(self) -> float:
        return self.ascent + self.descent

    def width(self, text: str) -> float:
        return sum(self._advance(char) for char in text)

    def _advance(self, char: str) -> float:
        if _has_no_width(char):
            return 0.0
        code = ord(char)
        if code >= 0x2E80:  # Chinese, Japanese, Korean, and emoji
            return WIDE_WIDTH * self.line_height
        other = OTHER_WIDTH * self.line_height
        return self.advances.get(code, other) if _is_latin(code) else other


def _is_latin(code: int) -> bool:
    """Letters and punctuation that all bundled fonts have, apart from a few rare ones."""
    return code < 0x250 or 0x1E00 <= code < 0x1F00 or 0x2000 <= code < 0x20D0


def _has_no_width(char: str) -> bool:
    return unicodedata.category(char) in ("Mn", "Me", "Cf")


@lru_cache
def font_metrics(font: str, bold: bool = False) -> FontMetrics:
    """The sizes of a font as libass uses them: ascent and descent from the OS/2 table."""
    weight = "Bold" if bold and font != "Anton" else "Regular"
    file = TTFont(FONT_DIR / f"{font}-{weight}.ttf", lazy=True)
    em = file["head"].unitsPerEm
    widths = file["hmtx"]
    return FontMetrics(
        advances={code: widths[name][0] / em for code, name in file.getBestCmap().items()},
        ascent=file["OS/2"].usWinAscent / em,
        descent=file["OS/2"].usWinDescent / em,
    )


@dataclass(frozen=True)
class Piece:
    """A word on a line, or a part of one."""

    text: str
    #: Which word of the caption it belongs to.
    word: int
    #: In pixels, without growing.
    width: float
    #: Which part of the word it is, from 0 to 1, for filling it over time.
    start: float
    end: float


@dataclass(frozen=True)
class Line:
    pieces: list[Piece]
    baseline: float


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Layout:
    lines: list[Line]
    #: Height of a line in pixels, which is the font size of libass.
    line_height: float
    #: Around all lines, padding included.
    box: Box


def is_right_to_left(text: str) -> bool:
    """Whether there is Hebrew, Arabic, or another script that runs to the left."""
    return any(unicodedata.bidirectional(char) in ("R", "AL") for char in text)


def lay_out(
    texts: Sequence[str],
    metrics: FontMetrics,
    *,
    frame: tuple[int, int],
    size: float,
    position: float,
    grow: float,
    edge: float,
    side_margin: float = SIDE_MARGIN,
) -> Layout:
    """Place the words of one caption.

    ``size`` and ``position`` are fractions of the frame height, as in the style. ``grow``
    is how much larger the spoken word gets, 1 when it does not. ``edge`` is what sticks
    out around the text in pixels: the outline. ``side_margin`` is a fraction of the height.
    """
    width, height = frame
    available = width - 2 * side_margin * height
    # Text of size 1 has an em of 1 / (ascent + descent) times its line height.
    em = height * size / metrics.line_height

    parts = [[(part, metrics.width(part)) for part in text.split()] for text in texts]
    longest = max((w * em * grow for word in parts for _, w in word), default=0.0)
    if longest > available:
        em *= max(MIN_SIZE, available / longest)

    lines = _break_lines(
        _pieces(parts, metrics, em, available / grow), metrics.width(" ") * em, grow, available
    )

    line_height = em * metrics.line_height
    above = metrics.ascent * em * (grow - 1)
    block = len(lines) * line_height + above
    padding = BOX_PADDING * line_height
    room = max(edge, padding)
    # Inside the picture, also when the position is at its very edge.
    bottom = min(max(height * (1 - position), block + room), height - room)

    widest = max((_line_width(line, metrics.width(" ") * em, grow) for line in lines), default=0.0)
    return Layout(
        lines=[
            Line(line, bottom - (len(lines) - 1 - index) * line_height - metrics.descent * em)
            for index, line in enumerate(lines)
        ],
        line_height=line_height,
        box=Box(
            x=(width - widest) / 2 - padding,
            y=bottom - block - padding,
            width=widest + 2 * padding,
            height=block + 2 * padding,
        ),
    )


def _pieces(
    parts: list[list[tuple[str, float]]], metrics: FontMetrics, em: float, available: float
) -> list[Piece]:
    pieces: list[Piece] = []
    for index, word in enumerate(parts):
        total = sum(width for _, width in word) or 1.0
        done = 0.0
        for text, _ in word:
            for chunk in _cut(text, metrics, available / em):
                width = metrics.width(chunk)
                pieces.append(Piece(chunk, index, width * em, done / total, (done + width) / total))
                done += width
    return pieces


def _cut(text: str, metrics: FontMetrics, available: float) -> list[str]:
    """Cut a word that is too long, as late as possible."""
    if metrics.width(text) <= available + 1e-6:
        return [text]
    chunks = [""]
    for char in text:
        # An accent or the second half of a joined emoji stays with what is before it.
        joined = _has_no_width(char) or chunks[-1].endswith("\u200d")
        if chunks[-1] and not joined and metrics.width(chunks[-1] + char) > available:
            chunks.append("")
        chunks[-1] += char
    return chunks


def _line_width(line: Sequence[Piece], space: float, grow: float) -> float:
    """The most room a line takes: while its longest word is the spoken one."""
    per_word: dict[int, float] = {}
    for piece in line:
        per_word[piece.word] = per_word.get(piece.word, 0.0) + piece.width
    growth = (grow - 1) * max(per_word.values(), default=0.0)
    return sum(per_word.values()) + space * (len(line) - 1) + growth


def _break_lines(
    pieces: list[Piece], space: float, grow: float, available: float
) -> list[list[Piece]]:
    """Fill lines from the top, then even out neighbouring ones, as libass would."""
    lines: list[list[Piece]] = [[]]
    for piece in pieces:
        if lines[-1] and _line_width([*lines[-1], piece], space, grow) > available:
            lines.append([])
        lines[-1].append(piece)

    def difference(upper: list[Piece], lower: list[Piece]) -> float:
        return abs(_line_width(upper, space, grow) - _line_width(lower, space, grow))

    changed = True
    while changed:
        changed = False
        for i in range(len(lines) - 1):
            upper, lower = lines[i], lines[i + 1]
            if len(upper) < 2:
                continue
            moved = (upper[:-1], [upper[-1], *lower])
            if (
                _line_width(moved[1], space, grow) <= available
                and difference(*moved) < difference(upper, lower) - EVEN_ENOUGH
            ):
                lines[i], lines[i + 1] = moved
                changed = True
    return lines
