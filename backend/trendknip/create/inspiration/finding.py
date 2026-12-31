"""What is known about one example, and one look out of several."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import zip_longest
from typing import Any

import numpy as np

from .. import look
from . import words
from .measure import Measured, oklab, to_rgb
from .sight import Seen

#: Between which darkness and light the horizon of the drawings stays readable.
_DARKEST, _LIGHTEST = 0.22, 0.97
#: Two accents closer than this look the same.
_SAME = 0.1

DEFAULT = look.Palette(
    sky="#4f8fd0",
    horizon="#f6dcc0",
    ground="#7fb069",
    light="#ffe2b8",
    accents=["#f2a65a", "#4d9de0", "#e15554", "#3bb273"],
)


class Finding(look.Part):
    """Words, colours, and numbers. Never a picture or a text of the example."""

    palette: look.Palette | None = None
    light: look.Light | None = None
    weather: look.Weather | None = None
    mood: look.Mood | None = None
    tone: look.Tone | None = None
    places: list[look.Place] = []
    height: look.Height | None = None
    distance: look.Distance | None = None
    shot_s: float | None = None
    captions: look.CaptionPlace | None = None
    words: str = ""
    figures: list[look.Character] = []


# --------------------------------------------------------------------------
# From one example
# --------------------------------------------------------------------------


def from_pictures(
    measured: Measured, *, shot_s: float | None, captions: look.CaptionPlace | None
) -> Finding:
    return Finding(
        palette=look.Palette(
            sky=_hex(measured.sky),
            horizon=_hex(measured.horizon),
            ground=_hex(measured.ground),
            light=_hex(_lit(measured.light)),
            accents=[_hex(value) for value in measured.accents],
        ),
        light=_light(measured),
        mood=_mood(measured, shot_s),
        shot_s=None if shot_s is None else round(min(15.0, max(1.0, shot_s)), 1),
        captions=captions,
        words=_describe(measured),
    )


def from_text(text: str) -> Finding:
    def first(table: Any) -> Any:
        return next(iter(words.most(text, table)), None)

    return Finding(
        places=words.most(text, words.PLACES, 2),
        light=first(words.LIGHTS),
        weather=first(words.WEATHERS),
        mood=first(words.MOODS),
        tone=first(words.TONES),
    )


def with_sight(finding: Finding, seen: Seen) -> Finding:
    """An AI knows better what is there, and measuring knows better which colours."""
    given = seen.model_dump(exclude_none=True, exclude={"figures"})
    told = {name: value for name, value in given.items() if value}
    described = ", ".join(part for part in (seen.words, finding.words) if part)
    figures = [_in_colours_of(finding.palette, figure) for figure in seen.figures]
    return finding.model_copy(
        update={**told, "words": described[: look.MAX_WORDS], "figures": figures}
    )


def _light(measured: Measured) -> look.Light:
    sky = float(oklab(measured.sky)[0])
    if measured.brightness < 0.42 and sky < 0.45:
        return "night"
    if measured.warmth > 0.35 and measured.brightness < 0.68:
        return "evening"
    return "day"


def _mood(measured: Measured, shot_s: float | None) -> look.Mood:
    fast = shot_s is not None and shot_s < 2.5
    if measured.brightness < 0.42:
        if measured.colourful > 0.3:
            return "mysterious"
        return "tense" if fast or measured.contrast > 0.6 else "sad"
    if measured.colourful > 0.35:
        return "exciting" if fast else "happy"
    return "exciting" if fast else "calm"


def _describe(measured: Measured) -> str:
    """In words, for an AI that makes pictures."""
    parts = [
        "dark" if measured.brightness < 0.42 else "bright" if measured.brightness > 0.62 else "",
        "warm" if measured.warmth > 0.3 else "cool" if measured.warmth < -0.2 else "",
        "vivid colours"
        if measured.colourful > 0.35
        else "muted colours"
        if measured.colourful > 0.12
        else "almost no colour",
        "strong contrast" if measured.contrast > 0.8 else "",
        "many small details"
        if measured.detail > 0.6
        else "clean and simple shapes"
        if measured.detail < 0.2
        else "",
    ]
    return ", ".join(part for part in parts if part)


def _lit(light: np.ndarray) -> np.ndarray:
    """Light that is grey or dim would leave a drawn scene without any."""
    lab = oklab(light)
    lab[0] = max(lab[0], 0.82)
    return to_rgb(lab)


def _in_colours_of(palette: look.Palette | None, figure: look.Character) -> look.Character:
    """Take the measured colour when the AI means that one: its "blue" can be any blue."""
    if palette is None:
        return figure
    known = [palette.ground, palette.sky, *palette.accents]

    def closest(colour: str) -> str:
        wanted = oklab(_numbers(colour))
        near = min(known, key=lambda other: _apart(wanted, oklab(_numbers(other))))
        return near if _apart(wanted, oklab(_numbers(near))) < 0.17 else colour

    return figure.model_copy(
        update={name: closest(getattr(figure, name)) for name in ("jacket", "trousers")}
        | ({"bag": closest(figure.bag)} if figure.bag else {})
    )


# --------------------------------------------------------------------------
# One look out of all
# --------------------------------------------------------------------------


def combine(findings: Sequence[Finding]) -> tuple[look.Look, list[look.Character]]:
    """The first example counts most: the user gave that one first."""
    shots = [finding.shot_s for finding in findings if finding.shot_s]
    shot_s = round(float(np.median(shots)), 1) if shots else None
    made = look.Look(
        palette=_palette([f.palette for f in findings if f.palette]),
        light=_majority(f.light for f in findings) or "day",
        weather=_majority(f.weather for f in findings) or "clear",
        mood=_majority(f.mood for f in findings) or "calm",
        places=_in_turn(f.places for f in findings)[: look.MAX_PLACES],
        camera=look.Camera(
            height=_majority(f.height for f in findings) or "normal",
            distance=_majority(f.distance for f in findings) or "normal",
            pace=_pace(shot_s),
        ),
        shot_s=shot_s,
        captions=_majority(f.captions for f in findings),
        tone=_majority(f.tone for f in findings),
        words=next((f.words for f in findings if f.words), ""),
    )
    figures = _in_turn(f.figures for f in findings)[: look.MAX_CHARACTERS]
    return made, figures


def _pace(shot_s: float | None) -> float:
    """Quick cuts go with quick movement: from 0.8 at 8 seconds to 1.4 at 1.5."""
    if shot_s is None:
        return 1.0
    return round(float(np.interp(shot_s, [1.5, 4, 8], [1.4, 1.1, 0.8])), 2)


def _majority[T](values: Iterable[T | None]) -> T | None:
    known = [value for value in values if value is not None]
    # Counter keeps the order in which they came, so the first wins when it is a draw.
    return Counter(known).most_common(1)[0][0] if known else None


def _in_turn[T](lists: Iterable[Sequence[T]]) -> list[T]:
    """The first of each, then the second of each, without doubles."""
    result: list[T] = []
    for row in zip_longest(*lists):
        result += [item for item in row if item is not None and item not in result]
    return result


def _palette(palettes: Sequence[look.Palette]) -> look.Palette:
    if not palettes:
        return DEFAULT
    accents: list[str] = []
    for colour in _in_turn(palette.accents for palette in palettes):
        lab = oklab(_numbers(colour))
        if all(_apart(lab, oklab(_numbers(other))) > _SAME for other in accents):
            accents.append(colour)
    return palettes[0].model_copy(update={"accents": accents[: look.MAX_ACCENTS]})


def _apart(one: np.ndarray, other: np.ndarray) -> float:
    return float(np.linalg.norm(one - other))


def _numbers(colour: str) -> np.ndarray:
    return np.array([int(colour[at : at + 2], 16) for at in (1, 3, 5)]) / 255


def _hex(rgb: np.ndarray) -> str:
    lab = oklab(rgb)
    lab[0] = np.clip(lab[0], _DARKEST, _LIGHTEST)
    return "#" + "".join(f"{round(float(value) * 255):02x}" for value in to_rgb(lab))
