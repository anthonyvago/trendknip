"""Colours that follow the mood, and small helpers for drawing."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import skia

WIDTH, HEIGHT = 1080, 1920

Rgb = np.ndarray


def rgb(text: str) -> Rgb:
    """``"ff8800"`` as three numbers from 0 to 1."""
    text = text.removeprefix("#")
    return np.array([int(text[i : i + 2], 16) for i in (0, 2, 4)], np.float64) / 255


def mix(a: Rgb, b: Rgb, part: float | np.ndarray) -> Rgb:
    return a + (b - a) * part


def colour(value: Rgb, alpha: float = 1.0) -> int:
    r, g, b = (int(max(0.0, min(1.0, float(v))) * 255 + 0.5) for v in value)
    return skia.Color(r, g, b, int(max(0.0, min(1.0, alpha)) * 255 + 0.5))


@dataclass(frozen=True)
class Look:
    """The colours of one scene."""

    sky_top: Rgb
    sky_low: Rgb
    #: What far away things turn into.
    haze: Rgb
    sun: Rgb
    #: Light from all sides.
    ambient: Rgb
    ground: Rgb
    ground2: Rgb
    accents: tuple[Rgb, ...]
    dark: bool = False


def _look(top: str, low: str, haze: str, sun: str, ambient: str, ground: str, ground2: str,
          accents: str, dark: bool = False) -> Look:  # fmt: skip
    return Look(
        *(rgb(top), rgb(low), rgb(haze), rgb(sun), rgb(ambient), rgb(ground), rgb(ground2)),
        accents=tuple(rgb(text) for text in accents.split()),
        dark=dark,
    )


#: Several for every mood, so videos with the same mood still differ.
LOOKS: dict[str, tuple[Look, ...]] = {
    "calm": (
        _look(
            "4f8fd0",
            "f6dcc0",
            "e9d6c8",
            "ffe2b8",
            "8fa6c8",
            "7fb069",
            "5f9355",
            "f2a65a 4d9de0 e15554 f7f3e3 3bb273",
        ),
        _look(
            "6a7fc2",
            "ffc9a8",
            "f0c8b4",
            "ffd0a0",
            "9a92c0",
            "8fae7a",
            "c9a27a",
            "ef8354 4f5d75 f4d58d 7fb7be d6e5e3",
        ),
        _look(
            "3f9fb5",
            "dff3e4",
            "cfe8de",
            "fff0c8",
            "86b4b8",
            "74b49b",
            "5c8d89",
            "f9c784 fc7a57 5bc0be f1faee 3a506b",
        ),
    ),
    "happy": (
        _look(
            "2f9bff",
            "bdeaff",
            "bfe6fb",
            "fff1c2",
            "9cc2ec",
            "7ed957",
            "58b947",
            "ff5d8f ffd23f 3ddc97 7b5cff ff8c42",
        ),
        _look(
            "ff8fb1",
            "ffe9c9",
            "ffd9cc",
            "fff0d0",
            "d9a6c8",
            "ffd166",
            "f4a259",
            "06d6a0 118ab2 ef476f ffffff 8338ec",
        ),
        _look(
            "5b6bff",
            "ffc6ec",
            "e6c2f5",
            "fff0e0",
            "a9a4f0",
            "9bf6ff",
            "72cbe0",
            "ffadad ffd6a5 fdffb6 ff70a6 70d6ff",
        ),
    ),
    "tense": (
        _look(
            "170f2b",
            "c0392b",
            "5a1f2e",
            "ff7a45",
            "7a63a0",
            "5c4a72",
            "46385c",
            "ff4d3d ffb02e 7f5af0 e8e2f4 2cb1bc",
            dark=True,
        ),
        _look(
            "0a1a24",
            "2f7f79",
            "18444a",
            "8ff0d8",
            "5a94a0",
            "3a6a74",
            "2b525d",
            "f25f4c ff8906 e8f1f2 13c4a3 5c7cfa",
            dark=True,
        ),
        _look(
            "1c1c22",
            "8a6a3a",
            "4a3d30",
            "ffc46b",
            "85808e",
            "6e645c",
            "524a46",
            "e63946 f4a261 e9e4d8 6c8ead ffd166",
            dark=True,
        ),
    ),
    "sad": (
        _look(
            "2b3a55",
            "9fb3c8",
            "8396ad",
            "d6e2f0",
            "63779a",
            "5d7387",
            "4a5d70",
            "7ea1c4 c9d6e2 d98f7a 4f6d7a e8d8c3",
        ),
        _look(
            "3a3350",
            "b79fb0",
            "8f8199",
            "f0d6d2",
            "6f6688",
            "6b6480",
            "565069",
            "c08497 f7d6bf 8d99ae edf2f4 5e548e",
        ),
    ),
    "mysterious": (
        _look(
            "0b1033",
            "4a3f9f",
            "2a2a6a",
            "b8a4ff",
            "7076c8",
            "3f7a8a",
            "2f5f78",
            "9d7bff 4fe3c1 ffd36e ff6fb5 e6e9ff",
            dark=True,
        ),
        _look(
            "06141f",
            "1f6f78",
            "123f4d",
            "9ff5e6",
            "5a9ab0",
            "33806f",
            "266259",
            "5ff2c4 f7c948 6fa8ff ff7f6b eafdf8",
            dark=True,
        ),
        _look(
            "1a0b2e",
            "8b2f7a",
            "4b1f58",
            "ffb3e6",
            "9466c4",
            "7a4f9c",
            "5c3b7c",
            "ff5fa2 ffc857 53d8fb c9a7ff f7eaff",
            dark=True,
        ),
    ),
    "exciting": (
        _look(
            "3a0ca3",
            "ff5d8f",
            "c04b9c",
            "ffe0a0",
            "8a5bd0",
            "ffbe0b",
            "fb8500",
            "06d6a0 3a86ff ffffff ff006e 8338ec",
        ),
        _look(
            "0077ff",
            "7cf5ff",
            "8fe0f5",
            "fff6c0",
            "7fb0f0",
            "ff9f1c",
            "f3722c",
            "ff206e fbff12 41ead4 ffffff 7209b7",
        ),
        _look(
            "120a3a",
            "ff6a3d",
            "7a2f5a",
            "ffc27a",
            "8a6ac8",
            "2ec4b6",
            "1f8f9a",
            "ffbf00 ff3864 e9ff70 ffffff 2de2e6",
            dark=True,
        ),
    ),
}


def from_palette(palette: dict[str, Any], light: str) -> Look:
    """The colours that the user chose, and what follows from them."""
    top, low, ground = rgb(palette["sky"]), rgb(palette["horizon"]), rgb(palette["ground"])
    night = light == "night"
    if night:
        # A light sky at night would hide the stars and the lit windows.
        top, low = _at_most(top, 0.16), _at_most(low, 0.42)
    accents = [rgb(text) for text in palette["accents"]]
    # The scenes use up to five different ones.
    while len(accents) < 5:
        accents.append(mix(accents[len(accents) % len(palette["accents"])], ground, 0.35))
    white = np.ones(3)
    return Look(
        sky_top=top,
        sky_low=low,
        haze=mix(low, top, 0.25 if not night else 0.4),
        sun=mix(rgb(palette["light"]), white, 0.35),
        ambient=mix(mix(top, white, 0.35), np.full(3, 0.6), 0.4) * (0.85 if night else 1.0),
        ground=ground,
        ground2=ground * 0.82,
        accents=tuple(accents),
        dark=night,
    )


def at_time(look: Look, time: str | None) -> Look:
    """The same colours by day, in the evening, or at night."""
    if time == "night" and not look.dark:
        top, low = mix(look.sky_top, rgb("0b1033"), 0.8), mix(look.sky_low, rgb("34408f"), 0.7)
        return replace(look, sky_top=top, sky_low=low, haze=mix(top, low, 0.6), sun=mix(look.sun, rgb("b8c4ff"), 0.6),
                       ambient=mix(look.ambient, rgb("6f78c4"), 0.6) * 0.85, dark=True)  # fmt: skip
    if time == "day" and look.dark:
        top, low = mix(look.sky_top, rgb("58a6f0"), 0.75), mix(look.sky_low, rgb("eef6ff"), 0.7)
        return replace(look, sky_top=top, sky_low=low, haze=mix(low, top, 0.2), sun=mix(look.sun, np.ones(3), 0.5),
                       ambient=mix(look.ambient, rgb("b4c2dc"), 0.6), dark=False)  # fmt: skip
    if time == "evening":
        top, low = mix(look.sky_top, rgb("3a3572"), 0.55), mix(look.sky_low, rgb("ff9d62"), 0.55)
        return replace(
            look,
            sky_top=top,
            sky_low=low,
            haze=mix(low, top, 0.35),
            sun=mix(look.sun, rgb("ffb070"), 0.6),
            dark=False,
        )
    return look


def _at_most(value: Rgb, lightness: float) -> Rgb:
    now = float(value @ np.array((0.3, 0.59, 0.11)))
    return value * min(1.0, lightness / max(now, 0.01))


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------


def smooth(value: float) -> float:
    """From 0 to 1 with a soft start and end."""
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def vertical(top: float, bottom: float, stops: list[tuple[float, int]]) -> Any:
    return skia.GradientShader.MakeLinear(
        [skia.Point(0, top), skia.Point(0, bottom)],
        [c for _, c in stops],
        [p for p, _ in stops],
    )


def sky(canvas: Any, look: Look, horizon: float) -> None:
    low = mix(look.sky_low, look.haze, 0.35)
    shader = vertical(
        0,
        horizon,
        [
            (0, colour(look.sky_top)),
            (0.55, colour(mix(look.sky_top, look.sky_low, 0.5))),
            (1, colour(low)),
        ],
    )
    canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
    if look.dark:
        stars(canvas, horizon * 0.8)


#: The same stars in every picture, far away and still.
_STARS = np.random.default_rng(4).random((120, 3))


def stars(canvas: Any, below: float) -> None:
    paint = skia.Paint(AntiAlias=True)
    for x, y, size in _STARS:
        paint.setColor(skia.Color(255, 255, 255, int((1 - y) * (60 + 170 * size))))
        canvas.drawCircle(x * WIDTH, y * below, 1 + 2 * size**3, paint)


def glow(canvas: Any, x: float, y: float, radius: float, value: Rgb, strength: float) -> None:
    """Soft light that is added to what is there."""
    if radius < 1 or strength <= 0:
        return
    shader = skia.GradientShader.MakeRadial(
        skia.Point(x, y),
        radius,
        [colour(value, strength), colour(value, strength * 0.35), colour(value, 0)],
        [0, 0.35, 1],
    )
    # Large light must not turn the sky into one white spot.
    blend = skia.BlendMode.kScreen if radius > 400 else skia.BlendMode.kPlus
    paint = skia.Paint(Shader=shader, BlendMode=blend, Dither=True)
    canvas.drawCircle(x, y, radius, paint)


def finish(canvas: Any, look: Look, *, vignette: float = 0.35) -> None:
    """Darker corners."""
    shader = skia.GradientShader.MakeRadial(
        skia.Point(WIDTH / 2, HEIGHT * 0.46),
        HEIGHT * 0.68,
        [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 0), colour(look.sky_top * 0.3, vignette)],
        [0, 0.5, 1],
    )
    canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
