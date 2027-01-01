"""One thing in the light, a treasure map, space, and the sea."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
import skia

from ..base import Setting
from ..figures import BLACK, WHITE, person
from ..look import HEIGHT, WIDTH, Rgb, colour, glow, mix, rgb, sky, smooth
from ..world import MIDDLE, Boxes, Camera, Light, draw, shadow, shine_at, turn
from .outside import rain

GOLD = rgb("ffc42e")


def _chest(b: Boxes, value: Rgb, t: float) -> None:
    wood = mix(rgb("9a5b2f"), value, 0.15)
    b.add((0, 0.35, 0), (1.5, 0.7, 1.0), wood)
    for x in (-0.6, 0.6):
        b.add((x, 0.36, 0), (0.14, 0.74, 1.04), GOLD * 0.9, lift=0.1)
    lid = min(1.0, max(0.0, (t - 0.8) / 1.2))
    angle = turn(0, 1.75 * lid * lid * (3 - 2 * lid))
    pivot = (0, 0.7, 0.5)
    b.add((0, 0.88, 0), (1.52, 0.34, 1.02), wood * 1.12, rotation=angle, around=pivot)
    b.add((0, 0.76, -0.53), (0.26, 0.3, 0.06), GOLD, rotation=angle, around=pivot, lift=0.15)
    if lid > 0.05:
        b.add((0, 0.66, 0), (1.34, 0.1, 0.86), GOLD, shine=0.9)
        for i in range(9):
            rise = 0.75 + lid * (0.35 + 0.18 * np.sin(t * 2 + i * 2.1))
            b.add((-0.52 + (i % 5) * 0.26, rise, -0.2 + (i % 3) * 0.2), (0.16, 0.16, 0.05), GOLD,
                  rotation=turn(t * 2 + i), shine=0.7)  # fmt: skip


def _key(b: Boxes, value: Rgb, t: float) -> None:
    for x, y, w, h in ((0, 1.55, 0.7, 0.18), (0, 1.0, 0.7, 0.18), (-0.27, 1.28, 0.17, 0.5), (0.27, 1.28, 0.17, 0.5),
                       (0, 0.45, 0.18, 0.95), (0.19, 0.1, 0.24, 0.14), (0.16, 0.36, 0.18, 0.13)):  # fmt: skip
        b.add((x, y, 0), (w, h, 0.18), GOLD, shine=0.25)


def _trophy(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.12, 0), (0.95, 0.24, 0.95), rgb("4a2f2a"))
    b.add((0, 0.36, 0), (0.55, 0.24, 0.55), GOLD * 0.9)
    b.add((0, 0.62, 0), (0.2, 0.32, 0.2), GOLD)
    for i, w in enumerate((0.6, 0.86, 1.0, 1.04)):
        b.add((0, 0.86 + i * 0.2, 0), (w, 0.2, w), GOLD * (0.94 + 0.03 * i), shine=0.2)
    for s in (-1, 1):
        b.add((s * 0.66, 1.3, 0), (0.3, 0.12, 0.16), GOLD)
        b.add((s * 0.76, 1.12, 0), (0.12, 0.4, 0.16), GOLD)
        b.add((s * 0.6, 0.96, 0), (0.3, 0.12, 0.16), GOLD)
    b.add((0, 1.22, -0.53), (0.3, 0.3, 0.04), WHITE, lift=0.15)


def _phone(b: Boxes, value: Rgb, t: float) -> None:
    shake = turn(0, 0, 0.05 * np.sin(t * 40) * (np.sin(t * 2.2) > 0.2))
    middle = (0, 0.95, 0)
    b.add(middle, (0.98, 1.8, 0.14), BLACK, rotation=shake)
    b.add(
        (0, 0.97, -0.08),
        (0.86, 1.6, 0.02),
        mix(value, rgb("1b2050"), 0.35),
        rotation=shake,
        around=middle,
        shine=0.9,
        lift=0.1,
    )
    for i in range(3):
        shown = min(1.0, max(0.0, (t - 0.5 - i * 0.9) * 4))
        if shown:
            side = -0.1 if i % 2 else 0.1
            b.add((side, 1.45 - i * 0.36, -0.1), (0.58 * shown, 0.26, 0.02), WHITE if i % 2 else value, rotation=shake,
                  around=middle, shine=1, lift=0.2)  # fmt: skip


def _gift(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.55, 0), (1.1, 1.1, 1.1), value)
    b.add((0, 1.14, 0), (1.24, 0.24, 1.24), value * 1.12)
    b.add((0, 0.62, 0), (0.24, 1.14, 1.14), WHITE, lift=0.1)
    b.add((0, 0.62, 0), (1.14, 1.14, 0.24), WHITE, lift=0.1)
    for s in (-1, 1):
        b.add((s * 0.24, 1.42, 0), (0.4, 0.26, 0.2), WHITE, rotation=turn(0, 0, s * 0.5))


def _door(b: Boxes, value: Rgb, t: float) -> None:
    for s in (-1, 1):
        b.add((s * 0.72, 1.1, 0), (0.2, 2.2, 0.3), rgb("e9e2d5"))
    b.add((0, 2.28, 0), (1.66, 0.2, 0.32), rgb("e9e2d5"))
    b.add((0, 1.1, 0.08), (1.24, 2.2, 0.04), mix(GOLD, WHITE, 0.5), shine=1)
    angle = -1.25 * min(1.0, max(0.0, (t - 0.6) / 2.6))
    pivot = (-0.62, 1.1, 0)
    b.add(
        (0, 1.1, -0.05),
        (1.24, 2.18, 0.1),
        value * 0.85,
        rotation=turn(angle),
        around=pivot,
        lift=0.1,
    )
    b.add((0.48, 1.05, -0.14), (0.1, 0.1, 0.1), GOLD, rotation=turn(angle), around=pivot, lift=0.2)


def _heart(b: Boxes, value: Rgb, t: float) -> None:
    rows = ("0110110", "1111111", "1111111", "0111110", "0011100", "0001000")
    beat = 1 + 0.07 * max(0.0, np.sin(t * 5)) ** 3
    for r, row in enumerate(rows):
        for c, on in enumerate(row):
            if on == "1":
                red = rgb("ff3b5c") * (1.12 if (r, c) in ((1, 1), (2, 1), (1, 2)) else 1 - 0.03 * r)
                b.add(
                    ((c - 3) * 0.24 * beat, 1.55 - r * 0.24 * beat, 0),
                    (0.24 * beat, 0.24 * beat, 0.36),
                    red,
                    shine=0.2,
                )


def _coins(b: Boxes, value: Rgb, t: float) -> None:
    for n, (x, z, high) in enumerate(
        ((0, 0, 9), (-0.62, 0.12, 6), (0.6, 0.2, 7), (0.2, -0.6, 4), (-0.4, -0.52, 3))
    ):
        for i in range(high):
            fall = max(0.0, 1.2 - (t * 2.4 - i * 0.16 - n * 0.1)) * 3
            if fall < 3:
                b.add(
                    (x + 0.03 * np.sin(i * 2.4 + n), 0.07 + i * 0.15 + fall, z),
                    (0.5, 0.12, 0.5),
                    GOLD * (1 if i % 2 else 0.86),
                    shine=0.15,
                )


def _letter(b: Boxes, value: Rgb, t: float) -> None:
    rise = 0.62 * min(1.0, max(0.0, (t - 0.8) / 1.0))
    b.add((0, 0.62, 0.03), (1.6, 1.05, 0.05), mix(value, WHITE, 0.5) * 0.85)
    b.add((0, 0.66 + rise, 0), (1.4, 0.95, 0.03), WHITE)
    for i in range(4):
        b.add(
            (-0.05 - 0.1 * (i % 2), 0.98 + rise - i * 0.17, -0.02),
            (1.05 - 0.2 * (i % 2), 0.05, 0.01),
            rgb("7a7f96"),
            lift=0.05,
        )
    b.add((0, 0.45, -0.05), (1.6, 0.7, 0.04), mix(value, WHITE, 0.5), lift=0.1)
    b.add((0, 0.6, -0.08), (0.26, 0.26, 0.04), rgb("d7263d"), lift=0.2)


def _sign(b: Boxes, value: Rgb, t: float) -> None:
    wood = mix(value, rgb("95613a"), 0.5)
    b.add((0, 0.6, 0.05), (0.2, 1.3, 0.16), wood * 0.75)
    b.add((0, 1.45, 0), (1.8, 0.95, 0.14), wood)
    b.add((0, 1.45, -0.08), (1.62, 0.78, 0.02), rgb("fff3dc"), lift=0.15, shine=0.35)


def _button(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.35, 0), (0.9, 0.7, 0.9), rgb("d9dbe6"))
    b.add((0, 0.72, 0), (1.0, 0.08, 1.0), rgb("a9adc0"), lift=0.05)
    press = 0.1 * (0.5 < (t * 0.8) % 1 < 0.62)
    b.add((0, 0.86 - press, 0), (0.62, 0.22, 0.62), value, shine=0.45, lift=0.1)


def _light(b: Boxes, value: Rgb, t: float) -> None:
    dark = rgb("33364a")
    b.add((0, 0.06, 0), (0.5, 0.12, 0.5), dark)
    b.add((0, 1.3, 0), (0.12, 2.5, 0.12), dark)
    b.add((0, 2.62, 0), (0.42, 0.44, 0.42), mix(rgb("ffe9b0"), value, 0.25), shine=1)
    b.add((0, 2.88, 0), (0.56, 0.1, 0.56), dark, lift=0.05)


def _flag(b: Boxes, value: Rgb, t: float) -> None:
    b.add((-0.7, 1.3, 0), (0.1, 2.6, 0.1), rgb("e9e2d5"))
    for column in range(7):
        wave = 0.09 * np.sin(t * 5 - column * 0.8) * (column + 1) / 4
        for row in range(4):
            light = (row + column) % 2
            b.add((-0.55 + column * 0.22, 2.38 - row * 0.22, wave), (0.22, 0.22, 0.05),
                  WHITE if light else mix(BLACK, value, 0.25), shine=0.15)  # fmt: skip


def _portal(b: Boxes, value: Rgb, t: float) -> None:
    for i in range(18):
        angle = i / 18 * 2 * np.pi + t * 0.4
        spot = (0.78 * np.cos(angle), 1.2 + 1.1 * np.sin(angle), 0)
        b.add(
            spot,
            (0.26, 0.26, 0.26),
            value * (0.75 + 0.25 * (i % 2)),
            rotation=turn(0, 0, angle),
            shine=0.5,
        )
    for i in range(5):
        size = 1 - i * 0.19
        inside = mix(value, WHITE, 0.25 + 0.16 * i)
        turned = turn(0, 0, t * (0.9 + 0.3 * i))
        b.add(
            (0, 1.2, 0.05 - i * 0.012),
            (1.15 * size, 1.15 * size, 0.01),
            inside,
            rotation=turned,
            shine=1,
            lift=-0.3 + 0.05 * i,
        )


def _clock(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 1.0, 0), (1.5, 1.5, 0.24), value)
    b.add((0, 1.0, -0.13), (1.26, 1.26, 0.02), WHITE, lift=0.1, shine=0.4)
    for i in range(12):
        way = i * np.pi / 6
        b.add(
            (0.52 * np.sin(way), 1.0 + 0.52 * np.cos(way), -0.15),
            (0.07, 0.07, 0.01),
            BLACK,
            lift=0.2,
        )
    for speed, long, wide in ((2.4, 0.46, 0.06), (0.2, 0.3, 0.09)):
        turned = turn(0, 0, -t * speed - 0.7)
        b.add(
            (0, 1.0 + long / 2, -0.17),
            (wide, long, 0.01),
            BLACK,
            rotation=turned,
            around=(0, 1.0, -0.17),
            lift=0.3,
        )
    for s in (-1, 1):
        b.add((s * 0.5, 0.14, 0), (0.18, 0.3, 0.2), value * 0.7)


def _crown(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.3, 0), (1.2, 0.32, 1.2), GOLD, shine=0.2)
    for x, z in (
        (-0.5, -0.5),
        (0, -0.5),
        (0.5, -0.5),
        (-0.5, 0.5),
        (0, 0.5),
        (0.5, 0.5),
        (-0.5, 0),
        (0.5, 0),
    ):
        high = 0.55 if x == 0 or z == 0 else 0.4
        b.add((x, 0.45 + high / 2, z), (0.2, high, 0.2), GOLD * 1.05, shine=0.25)
        b.add((x, 0.5 + high, z), (0.16, 0.16, 0.16), value, shine=0.5)


def _wall(b: Boxes, value: Rgb, t: float) -> None:
    for row in range(6):
        for i in range(5):
            x = -1.0 + i * 0.5 + (0.12 if row % 2 else -0.12)
            shade = value * (0.8 + 0.07 * ((row * 5 + i * 3) % 4))
            b.add((x, 0.2 + row * 0.38, 0), (0.48, 0.36, 0.4), shade)


def _gap(b: Boxes, value: Rgb, t: float) -> None:
    """A hole in the floor. Drawn flat, with a glow deep inside."""
    b.add((0, 0.012, 0), (1.5, 0.01, 2.2), rgb("1a1426"), flat=True, lift=-2)
    b.add((0, 0.014, 0.12), (1.2, 0.01, 1.7), rgb("0a0712"), flat=True, lift=-1.9)
    for s in (-1, 1):
        b.add((s * 0.78, 0.03, 0), (0.1, 0.08, 2.3), rgb("ffd23f"), lift=-1.5)


def _fire(b: Boxes, value: Rgb, t: float) -> None:
    for i in range(4):
        b.add((0, 0.1, 0), (0.95, 0.16, 0.18), rgb("6b4226"), rotation=turn(i * np.pi / 4))
    for i in range(12):
        up = (t * (1.1 + 0.1 * (i % 3)) + i / 12) % 1
        size = 0.42 * (1 - up) + 0.05
        spot = (0.2 * np.sin(i * 2.4) * (1 - up), 0.2 + up * 1.15, 0.2 * np.cos(i * 2.4) * (1 - up))
        b.add(
            spot,
            (size, size, size),
            mix(rgb("ffe27a"), rgb("ff5a2b"), up),
            rotation=turn(i + t * 2),
            shine=1,
        )


def _crystal(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.08, 0), (1.0, 0.16, 0.9), rgb("5d5a6e"))
    for x, z, high, wide, lean in ((0, 0, 1.5, 0.4, 0.0), (-0.32, 0.05, 0.95, 0.3, 0.3), (0.34, -0.05, 1.1, 0.32, -0.26),
                                   (0.12, -0.3, 0.7, 0.24, -0.12), (-0.2, -0.28, 0.55, 0.22, 0.18)):  # fmt: skip
        around, foot = turn(0.7, 0, lean), (x, 0.1, z)
        light = 0.62 + 0.12 * np.sin(t * 3 + x * 7)
        b.add(
            (x, 0.1 + high / 2, z),
            (wide, high, wide),
            value * 1.05,
            rotation=around,
            around=foot,
            shine=light,
        )
        b.add(
            (x, 0.1 + high * 1.06, z),
            (wide * 0.6, high * 0.16, wide * 0.6),
            mix(value, WHITE, 0.5),
            rotation=around,
            around=foot,
            shine=0.85,
        )


def _creature(b: Boxes, value: Rgb, t: float) -> None:
    hop = 0.12 * abs(np.sin(t * 4))
    b.add((0, 0.5 + hop, 0), (0.8, 0.72, 0.7), value)
    b.add((0, 0.36 + hop, -0.34), (0.5, 0.36, 0.06), mix(value, WHITE, 0.55), lift=0.1)
    blink = 0.15 if (t * 0.5) % 1 < 0.05 else 1.0
    for s in (-1, 1):
        b.add(
            (s * 0.3, 0.98 + hop, 0),
            (0.16, 0.34, 0.16),
            value * 0.9,
            rotation=turn(0, 0, -s * 0.25),
        )
        b.add((s * 0.19, 0.64 + hop, -0.36), (0.2, 0.24 * blink, 0.04), WHITE, lift=0.15, shine=0.7)
        b.add((s * 0.17, 0.63 + hop, -0.39), (0.1, 0.14 * blink, 0.03), BLACK, lift=0.2)
        b.add((s * 0.22, 0.1 + hop * 0.6, -0.05), (0.24, 0.2, 0.3), value * 0.75)
        flap = turn(0, 0, s * (0.5 + 0.5 * np.sin(t * 9)))
        b.add(
            (s * 0.62, 0.68 + hop, 0.12),
            (0.5, 0.08, 0.36),
            mix(value, WHITE, 0.4),
            rotation=flap,
            around=(s * 0.38, 0.62 + hop, 0.12),
            shine=0.3,
        )


def _robot(b: Boxes, value: Rgb, t: float) -> None:
    grey = mix(rgb("c3c9d8"), value, 0.25)
    turned = turn(0.25 * np.sin(t * 1.4))
    b.add((0, 0.62, 0), (0.78, 0.7, 0.55), grey)
    b.add((0, 0.64, -0.29), (0.44, 0.34, 0.04), value, lift=0.1, shine=0.4)
    b.add((0, 1.24, 0), (0.7, 0.48, 0.52), mix(grey, WHITE, 0.3), rotation=turned)
    b.add(
        (0, 1.25, -0.27),
        (0.56, 0.24, 0.04),
        rgb("1c2233"),
        rotation=turned,
        around=(0, 1.24, 0),
        lift=0.15,
    )
    b.add((0, 1.58, 0), (0.05, 0.22, 0.05), rgb("7c8296"))
    b.add((0, 1.72, 0), (0.14, 0.14, 0.14), value, shine=0.9)
    for s in (-1, 1):
        b.add(
            (s * 0.14, 1.26, -0.3),
            (0.1, 0.12, 0.03),
            rgb("7ff0ff"),
            rotation=turned,
            around=(0, 1.24, 0),
            shine=1,
            lift=0.25,
        )
        b.add(
            (s * 0.5, 0.6, 0),
            (0.16, 0.56, 0.2),
            grey * 0.8,
            rotation=turn(0, 0.5 * np.sin(t * 3 + s)),
            around=(s * 0.5, 0.9, 0),
        )
        b.add((s * 0.22, 0.14, 0), (0.26, 0.28, 0.4), grey * 0.65)


def _shelf(b: Boxes, value: Rgb, t: float) -> None:
    wood = rgb("8a5a35")
    b.add((0, 1.15, 0.2), (1.9, 2.3, 0.06), wood * 0.6)
    for s in (-1, 1):
        b.add((s * 0.95, 1.15, 0), (0.1, 2.3, 0.45), wood)
    colours = (value, rgb("3178d6"), rgb("35b25a"), rgb("f2b21d"), rgb("e0383e"), rgb("8b4fd0"))
    for row in range(5):
        b.add((0, 0.06 + row * 0.55, 0), (1.9, 0.08, 0.45), wood, lift=0.05)
        for i in range(9 if row < 4 else 0):
            n = row * 7 + i * 3
            if n % 8:
                high = 0.3 + 0.03 * (n % 5)
                b.add(
                    (-0.78 + i * 0.195, 0.1 + row * 0.55 + high / 2, -0.03),
                    (0.15, high, 0.3),
                    colours[n % 6],
                    lift=0.08,
                )


def _bear(b: Boxes, value: Rgb, t: float) -> None:
    light = mix(value, WHITE, 0.5)
    b.add((0, 0.42, 0), (0.62, 0.62, 0.5), value)
    b.add((0, 0.4, -0.26), (0.38, 0.38, 0.04), light, lift=0.1)
    b.add((0, 0.98, 0), (0.62, 0.52, 0.5), value)
    b.add((0, 0.88, -0.28), (0.28, 0.2, 0.08), light, lift=0.1)
    b.add((0, 0.94, -0.33), (0.1, 0.07, 0.04), BLACK, lift=0.2)
    for s in (-1, 1):
        b.add((s * 0.25, 1.28, 0), (0.2, 0.18, 0.14), value * 0.85)
        b.add((s * 0.15, 1.04, -0.26), (0.08, 0.1, 0.03), BLACK, lift=0.18)
        b.add(
            (s * 0.38, 0.5, -0.08), (0.2, 0.4, 0.22), value * 0.92, rotation=turn(0, -0.4, s * 0.4)
        )
        b.add((s * 0.22, 0.14, -0.28), (0.24, 0.24, 0.46), value * 0.9)


def _block(b: Boxes, value: Rgb, t: float) -> None:
    beat = 1 + 0.05 * np.sin(t * 4)
    b.add((0, 0.6, 0), (0.8 * beat,) * 3, value, rotation=turn(t * 0.7, 0.35), shine=0.55)
    for i in range(6):
        way = t * 1.2 + i * np.pi / 3
        spot = (0.85 * np.cos(way), 0.6 + 0.3 * np.sin(t * 2 + i), 0.85 * np.sin(way))
        b.add(spot, (0.12, 0.12, 0.12), mix(value, WHITE, 0.4), rotation=turn(way), shine=0.9)


def _photo(b: Boxes, value: Rgb, t: float) -> None:
    """A photo in a frame. In grey it is a dull one, in any other colour a good one."""
    dull = float(np.ptp(np.asarray(value))) < 0.08
    b.add((0, 0.8, 0), (1.7, 1.3, 0.08), WHITE, shine=0.3)
    sky = rgb("9a9da6") if dull else rgb("ffb26b")
    hill = rgb("7b7f88") if dull else rgb("2f9e6e")
    sun = rgb("a9acb4") if dull else rgb("fff1a8")
    b.add((0, 0.86, -0.05), (1.5, 1.02, 0.02), sky, lift=0.1, shine=0.5)
    b.add((0, 0.52, -0.07), (1.5, 0.34, 0.02), hill, lift=0.15, shine=0.3)
    b.add((-0.35, 0.72, -0.075), (0.5, 0.3, 0.02), hill * 0.85, lift=0.17, shine=0.3)
    b.add((0.38, 1.08, -0.08), (0.26, 0.26, 0.02), sun, lift=0.2, shine=1.0)


def _camera(b: Boxes, value: Rgb, t: float) -> None:
    b.add((0, 0.7, 0), (1.5, 0.95, 0.5), BLACK)
    b.add((0, 0.98, -0.01), (1.52, 0.2, 0.52), value)
    b.add((-0.35, 1.27, 0), (0.45, 0.2, 0.34), BLACK)
    b.add((0.1, 0.62, -0.34), (0.72, 0.72, 0.24), rgb("3a3d4a"), lift=0.1)
    b.add((0.1, 0.62, -0.48), (0.5, 0.5, 0.06), rgb("7fb4e8"), lift=0.2, shine=0.9)
    flash = 1.0 if (t % 1.8) < 0.12 else 0.0
    b.add(
        (0.52, 1.02, -0.28),
        (0.28, 0.2, 0.06),
        mix(rgb("c9cdd8"), WHITE, flash),
        lift=0.2,
        shine=0.4 + flash,
    )


THINGS: dict[str, Callable[[Boxes, Rgb, float], None]] = {
    "chest": _chest,
    "key": _key,
    "trophy": _trophy,
    "phone": _phone,
    "gift": _gift,
    "door": _door,
    "heart": _heart,
    "coins": _coins,
    "letter": _letter,
    "sign": _sign,
    "button": _button,
    "light": _light,
    "flag": _flag,
    "portal": _portal,
    "clock": _clock,
    "crown": _crown,
    "wall": _wall,
    "gap": _gap,
    "fire": _fire,
    "crystal": _crystal,
    "creature": _creature,
    "robot": _robot,
    "shelf": _shelf,
    "bear": _bear,
    "block": _block,
    "photo": _photo,
    "camera": _camera,
}


#: These stand on the ground. The others float a little.
STANDING = (_chest, _door, _coins, _sign, _button, _light, _flag, _portal, _wall, _gap, _fire,
            _crystal, _creature, _robot, _shelf, _bear)  # fmt: skip

#: The top of what the thing stands on.
FLOOR = -0.1


class Thing(Setting):
    #: More room for people next to the thing.
    wider = 0.0
    name = "thing"
    description = "one thing large in the light: a chest, key, trophy, phone, gift, door, sign or something else"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        names = list(THINGS)
        wanted = self.details.thing
        self.make = THINGS[wanted if wanted in THINGS else names[int(rng.integers(len(names)))]]
        self.value = look.accents[int(rng.integers(len(look.accents)))]
        # These have a front that should stay in view.
        self.still = self.make in (
            _chest,
            _phone,
            _door,
            _letter,
            _sign,
            _light,
            _flag,
            _portal,
            _clock,
            _wall,
            _gap,
            _creature,
            _robot,
            _shelf,
            _bear,
        )
        b = Boxes()
        for i, (size, height) in enumerate(((3.6, 0.2), (2.9, 0.22), (2.3, 0.24))):
            wide = size + self.wider
            value = mix(look.ground, WHITE, 0.08 * i)
            b.add((0, -0.66 + i * 0.22, 0), (wide, height, size), value)
        self.base = b.frozen()
        self.blocks = [(rng.uniform(-6, 6), rng.uniform(-3, 7), rng.uniform(3, 11), rng.uniform(0.25, 0.8),
                        look.accents[int(rng.integers(len(look.accents)))], rng.uniform(0, 6)) for _ in range(34)]  # fmt: skip
        self.sparks = rng.random((36, 4))

    def draw(self, canvas: Any, t: float) -> None:
        part = t / max(self.duration_s, 4)
        eye = (0.9 * np.sin(t * 0.32 - 0.5), 1.75, -5.4 + 1.2 * part)
        camera = Camera.towards(eye, (0, 0.72, 0), 1.0)
        place = Boxes()
        group = Boxes()
        self.make(group, self.value, t)
        hover = 0.0 if self.make in STANDING else 0.16 + 0.07 * np.sin(t * 2)
        spin = 0.32 * np.sin(t * 0.9) if self.still else t * 0.9
        # Falls down and bounces.
        fall = max(0.0, 1 - t / 0.35) ** 2 * 3 + 0.35 * abs(np.sin(t * 9)) * max(0.0, 0.8 - t)
        place.add_group(group, (0, FLOOR + hover + fall, 0), spin, 1.15)
        self.backdrop(canvas, camera, t, place, [(0, 0, 0.95)])

    def backdrop(
        self, canvas: Any, camera: Camera, t: float, b: Boxes,
        feet: Sequence[tuple[float, float, float]] = (),
    ) -> None:  # fmt: skip
        look = self.look
        sky(canvas, look, HEIGHT * 1.05)
        self._rays(canvas, t)
        far = Boxes()
        for x, y, z, size, value, luck in self.blocks:
            far.add((x, y + 0.3 * np.sin(t * 0.8 + luck), z), (size, size, size), mix(value, look.haze, 0.25),
                    rotation=turn(t * 0.3 + luck, t * 0.2 + luck))  # fmt: skip
        light = Light((-0.4, 0.75, -0.65), 9, 30)
        draw(canvas, camera, far.frozen(), look, light)
        glow(canvas, WIDTH / 2, HEIGHT * 0.36, 820, mix(look.sun, self.value, 0.3), 0.5)
        draw(canvas, camera, self.base, look, light)
        for x, z, size in feet:
            shadow(canvas, camera, (x, FLOOR + 0.01, z), size, 0.4)
        draw(canvas, camera, b.frozen(), look, light)
        paint = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus)
        for a, c, speed, size in self.sparks:
            y = ((c - t * 0.06 * (0.4 + speed)) % 1) * HEIGHT
            x = (0.12 + 0.76 * a + 0.02 * np.sin(t + c * 9)) * WIDTH
            paint.setColor(colour(look.sun, 0.45 * abs(np.sin(t * (1 + speed) + a * 9))))
            canvas.save()
            canvas.translate(x, y)
            canvas.rotate(45)
            canvas.drawRect(
                skia.Rect.MakeXYWH(-5 * size, -5 * size, 5 + 10 * size, 5 + 10 * size), paint
            )
            canvas.restore()

    def _rays(self, canvas: Any, t: float) -> None:
        x, y = WIDTH / 2, HEIGHT * 0.36
        path = skia.Path()
        for i in range(12):
            angle = i * np.pi / 6 + t * 0.12
            path.moveTo(x, y)
            for edge in (angle - 0.11, angle + 0.11):
                path.lineTo(x + np.cos(edge) * 2000, y + np.sin(edge) * 2000)
            path.close()
        value = mix(self.look.sun, WHITE, 0.3)
        shader = skia.GradientShader.MakeRadial(
            skia.Point(x, y), 1250, [colour(value, 0.3), colour(value, 0)]
        )
        canvas.drawPath(path, skia.Paint(AntiAlias=True, Shader=shader))


class Space(Setting):
    name = "space"
    description = "a small rocket flies through space past planets and stars"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        self.stars = rng.random((260, 4))
        self.deep = mix(look.sky_top, rgb("070a22"), 0.75)
        self.clouds = [(rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), rng.uniform(500, 1000),
                        look.accents[int(rng.integers(len(look.accents)))]) for _ in range(5)]  # fmt: skip
        self.planet = [look.accents[i] for i in rng.permutation(len(look.accents))[:3]]
        self.side = float(rng.choice((-1, 1)))
        self.bands = rng.uniform(0.3, 1, 9)
        self.rocks = [
            (
                rng.uniform(-9, 9),
                rng.uniform(-9, 9),
                rng.uniform(0, 60),
                rng.uniform(0.3, 1.1),
                rng.uniform(0, 6),
            )
            for _ in range(34)
        ]
        self.body = look.accents[int(rng.integers(len(look.accents)))]

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        self.backdrop_sky(canvas, t)
        camera = Camera((0, 0, -7))
        rocks = Boxes()
        for rx, ry, rz, large, spin in self.rocks:
            away = float((rz - t * 5) % 60 - 4)
            if np.hypot(rx, ry) > 2.8:
                rocks.add((rx, ry, away), (large, large * 0.8, large), mix(rgb("8d86a8"), look.haze, 0.3),
                      rotation=turn(spin + t * 0.6, spin + t * 0.4))  # fmt: skip
        draw(canvas, camera, rocks.frozen(), look, Light((-0.6 * self.side, 0.6, -0.5), 20, 55))
        self._rocket(canvas, camera, t)

    def backdrop_sky(self, canvas: Any, t: float) -> None:
        """Stars and the planet, without the rocket."""
        canvas.clear(colour(self.deep))
        for x, y, radius, value in self.clouds:
            glow(canvas, x + 30 * np.sin(t * 0.1 + x), y, radius, value, 0.24)
        paint = skia.Paint(AntiAlias=True, StrokeCap=skia.Paint.kRound_Cap)
        for a, b, depth, luck in self.stars:
            near = (depth - t * 0.07) % 1 + 0.06
            angle, wide = a * 2 * np.pi, (0.05 + b) * 190
            x, y = (
                WIDTH / 2 + np.cos(angle) * wide / near,
                HEIGHT * MIDDLE + np.sin(angle) * wide / near,
            )
            tail = 1 + 0.02 / near
            paint.setColor(
                skia.Color(
                    255, 255, 255, int(255 * min(1, (1.06 - near) * 1.3) * (0.4 + 0.6 * luck))
                )
            )
            paint.setStrokeWidth(1 + 1.9 * (1.06 - near) + luck)
            canvas.drawLine(
                x,
                y,
                WIDTH / 2 + (x - WIDTH / 2) * tail,
                HEIGHT * MIDDLE + (y - HEIGHT * MIDDLE) * tail,
                paint,
            )
        part = t / max(self.duration_s, 5)
        self._planet(
            canvas,
            WIDTH * (0.5 + self.side * 0.3),
            HEIGHT * (0.15 + 0.04 * part),
            250 + 70 * part,
            t,
        )

    def _planet(self, canvas: Any, x: float, y: float, r: float, t: float) -> None:
        first, second, ring = self.planet
        glow(canvas, x, y, r * 1.9, first, 0.4)
        self._ring(canvas, x, y, r, ring, behind=True)
        canvas.save()
        canvas.clipPath(skia.Path().addCircle(x, y, r), doAntiAlias=True)
        canvas.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Color=colour(first)))
        paint = skia.Paint(AntiAlias=True)
        canvas.translate(x, y)
        canvas.rotate(-18 * self.side)
        for i, strength in enumerate(self.bands):
            paint.setColor(colour(mix(first, second, float(strength)), 0.75))
            top = -r + i * r * 2 / 9 + 6 * np.sin(t * 0.5 + i)
            canvas.drawRect(
                skia.Rect.MakeXYWH(-r, top, 2 * r, r * 2 / 9 * (0.4 + 0.6 * float(strength))), paint
            )
        canvas.restore()
        shade = skia.GradientShader.MakeRadial(
            skia.Point(x + self.side * r * 0.5, y - r * 0.5), r * 1.75,
            [skia.Color(255, 255, 255, 70), colour(self.deep, 0), colour(self.deep, 0.88)], [0, 0.42, 1])  # fmt: skip
        canvas.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Shader=shade))
        self._ring(canvas, x, y, r, ring, behind=False)

    def _ring(self, canvas: Any, x: float, y: float, r: float, value: Rgb, *, behind: bool) -> None:
        canvas.save()
        canvas.translate(x, y)
        canvas.rotate(-18 * self.side)
        for size, width, alpha in ((1.75, 0.14, 0.8), (1.5, 0.08, 0.5), (1.98, 0.05, 0.45)):
            paint = skia.Paint(
                AntiAlias=True,
                Style=skia.Paint.kStroke_Style,
                StrokeWidth=r * width,
                Color=colour(value, alpha),
            )
            box = skia.Rect.MakeLTRB(-r * size, -r * size * 0.26, r * size, r * size * 0.26)
            canvas.drawArc(box, 180 if behind else 0, 180, False, paint)
        canvas.restore()

    def _rocket(self, canvas: Any, camera: Camera, t: float) -> None:
        x, y = 0.55 * np.sin(t * 0.7), -0.75 + 0.3 * np.sin(t * 0.9) - 3.2 * (1 - smooth(t * 1.3))
        shake = 1 + 0.12 * np.sin(t * 31)
        shine_at(canvas, camera, (x - 0.12, y - 1.35, -1), 2.1 * shake, rgb("ff9d3b"), 0.75)
        b, r = Boxes(), Boxes()
        for i, w in enumerate((0.72, 0.8, 0.8, 0.8, 0.72, 0.54, 0.32)):
            r.add((0, -0.75 + i * 0.3, 0), (w, 0.3, w), WHITE if i < 5 else self.body)
        r.add((0, -0.78, 0), (0.84, 0.12, 0.84), self.body, lift=0.1)
        r.add((0, 0.2, -0.41), (0.42, 0.42, 0.06), self.body * 0.7, lift=0.1)
        r.add((0, 0.2, -0.44), (0.3, 0.3, 0.04), rgb("9fe7ff"), shine=0.8, lift=0.2)
        for s in (-1, 1):
            r.add((s * 0.52, -0.72, 0), (0.28, 0.66, 0.16), self.body)
            r.add((s * 0.66, -0.98, 0), (0.16, 0.34, 0.16), self.body * 0.85)
        for i, (w, value) in enumerate(((0.5, "ffe9a0"), (0.38, "ffb13b"), (0.22, "ff6a2b"))):
            r.add((0, -1.1 - i * 0.3 * shake, 0), (w, 0.32 * shake, w), rgb(value), shine=1)
        b.add_group(r, (x, y, -1), 0.5 * np.sin(t * 0.8))
        draw(canvas, camera, b.frozen(), self.look, Light((-0.6 * self.side, 0.6, -0.5), 20, 55))


class Sea(Setting):
    name = "sea"
    description = "a small boat with a figure on a wide sea of blocks, calm water or a storm"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        self.storm = look.dark or self.details.rain
        self.water = mix(rgb("2c8fc7"), look.sky_top, 0.4)
        x, z = np.meshgrid(np.arange(-15, 16) * 1.0, np.arange(-5, 40) * 1.0, indexing="ij")
        self.x, self.z = x.ravel(), z.ravel()
        self.phase = rng.random(3) * 6
        self.who = self.cast.next()
        self.sail = look.accents[int(rng.integers(len(look.accents)))]
        self.drops = rng.random((170, 4))
        b = Boxes()
        side = float(rng.choice((-1, 1)))
        for i, w in enumerate((7, 5.4, 3.6, 1.8)):
            b.add((side * 9, 0.2 + i * 0.9, 34), (w, 0.9, 4), mix(look.ground, look.ground2, i / 4))
        b.add((side * 9.4, 5.2, 34), (0.8, 3.2, 0.8), WHITE)
        b.add((side * 9.4, 7.0, 34), (1.1, 0.7, 1.1), rgb("ffd98a"), shine=1)
        self.tower = (side * 9.4, 7.0, 34)
        self.island = b.frozen()

    def wave(self, x: Any, z: Any, t: float) -> Any:
        a, b, c = self.phase
        high = 0.42 if self.storm else 0.14
        return high * (
            np.sin(x * 0.45 + t * 1.3 + a)
            + np.sin(z * 0.6 - t * 1.6 + b)
            + 0.6 * np.sin((x + z) * 0.33 + t * 0.9 + c)
        )

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        part = t / max(self.duration_s, 5)
        camera = self.camera(
            (2.4 - 3.4 * part, 2.7, -5.2),
            (0, 1.35, 3),
            0.9,
            0.035 * np.sin(t * 0.9) * (2 if self.storm else 1),
        )
        sky(canvas, look, camera.horizon + 40)
        shine_at(canvas, camera, (4, 14, 70), 46, look.sun, 0.6)
        high = self.wave(self.x, self.z, t)
        b = Boxes()
        crest = np.clip((high / (0.42 if self.storm else 0.14) - 1.0) / 1.6, 0, 1)
        for x, z, y, white in zip(self.x, self.z, high, crest, strict=True):
            b.add(
                (x, y - 1, z),
                (1, 2, 1),
                mix(self.water * (0.9 + 0.12 * ((x + z) % 2)), WHITE, float(white) * 0.6),
            )
        draw(canvas, camera, self.island + b.frozen(), look, Light((-0.3, 0.8, 0.3), 14, 42))
        y = float(self.wave(0.0, 2.0, t)) + 0.05
        boat = Boxes()
        wood = rgb("a8683a")
        boat.add((0, 0.12, 0), (1.25, 0.3, 2.3), wood)
        boat.add((0, 0.2, 1.35), (0.85, 0.28, 0.5), wood * 1.05)
        for s in (-1, 1):
            boat.add((s * 0.62, 0.42, 0), (0.12, 0.36, 2.3), wood * 1.15)
        boat.add((0, 0.42, -1.12), (1.25, 0.36, 0.12), wood * 1.1)
        boat.add((0, 1.75, 0.5), (0.1, 3.0, 0.1), wood * 0.8)
        for i in range(5):
            boat.add(
                (0.12 + 0.05 * np.sin(t * 2 + i), 2.95 - i * 0.36, 0.46),
                (0.5 + i * 0.24, 0.36, 0.07),
                self.sail if i % 2 else WHITE,
            )
        boat.add_group(person(self.who, "stand", t), (-0.12, 0.27, -0.45), 0.35)
        tilt = float(self.wave(0.0, 3.0, t) - self.wave(0.0, 1.0, t)) * -0.4
        leap = (t - 0.25) / 1.1
        if 0 < leap < 1:
            fish = Boxes()
            fish.add((0, 0, 0), (0.2, 0.3, 0.75), mix(self.sail, WHITE, 0.25), shine=0.2)
            fish.add((0, 0, -0.48), (0.08, 0.36, 0.22), self.sail)
            fish.add((0, 0.2, 0.02), (0.07, 0.18, 0.24), self.sail * 0.9)
            arc = Boxes()
            place = (
                1.5 - 0.5 * leap,
                float(self.wave(1.3, 1.0, t)) - 0.3 + 5.6 * leap * (1 - leap),
                0.3 + 1.6 * leap,
            )
            arc.add_group(fish, place, -0.35, 1, 1.9 * (leap - 0.5))
            draw(canvas, camera, arc.frozen(), look, Light((-0.3, 0.8, -0.4), 14, 42))
        whole = Boxes()
        whole.add_group(boat, (0, y, 2), 0.35 + 0.1 * np.sin(t * 0.4), 1, tilt)
        draw(canvas, camera, whole.frozen(), look, Light((-0.3, 0.8, -0.4), 14, 42))
        shine_at(
            canvas, camera, self.tower, 5, rgb("ffe3a1"), 0.3 + 0.3 * max(0.0, np.sin(t * 1.6))
        )
        if self.storm:
            rain(canvas, self.drops, t, mix(look.sky_low, WHITE, 0.6), slant=0.28)
            if np.sin(t * 1.9 + self.phase[0]) > 0.985:
                canvas.drawColor(skia.Color(255, 255, 255, 60))


class Map(Setting):
    name = "map"
    description = "an old treasure map on which a dotted route is drawn to a cross"

    def prepare(self) -> None:
        rng = self.rng
        self.paper = rgb("f3dfb4")
        self.ink = rgb("5b3a21")
        self.land = mix(self.look.ground, self.paper, 0.5)
        self.water = mix(mix(rgb("8cc3cf"), self.look.sky_low, 0.3), self.paper, 0.45)
        self.blobs = [self._island(rng, x, y, r) for x, y, r in
                      ((330, 1500, 330), (760, 1080, 340), (300, 720, 290), (770, 380, 260))]  # fmt: skip
        points = [
            (330, 1560),
            (520, 1420),
            (420, 1290),
            (700, 1130),
            (850, 960),
            (560, 860),
            (320, 760),
            (400, 580),
            (620, 490),
            (800, 350),
        ]
        self.points = np.array(points, np.float64) + rng.normal(size=(10, 2)) * 34
        if rng.random() < 0.5:
            self.points[:, 0] = WIDTH - self.points[:, 0]
            flip = skia.Matrix().setScale(-1, 1, WIDTH / 2, 0)
            for blob in self.blobs:
                blob.transform(flip)
        self.marks: list[tuple[float, float, str]] = []
        for i in range(26):
            x, y = rng.uniform(80, WIDTH - 80), rng.uniform(120, HEIGHT - 120)
            on_land = any(blob.contains(x, y) for blob in self.blobs)
            if np.hypot(*(self.points - (x, y)).T).min() > 95 and all(
                np.hypot(x - a, y - b) > 110 for a, b, *_ in self.marks
            ):
                self.marks.append((x, y, ("tree", "hill")[i % 2] if on_land else "wave"))
        self.spots = rng.random((40, 4))

    def _island(self, rng: np.random.Generator, x: float, y: float, r: float) -> Any:
        path, size = skia.Path(), 60
        cells = {(i, k) for i in range(-6, 7) for k in range(-6, 7)
                 if np.hypot(i, k) * size < r * (0.82 + 0.3 * rng.random())}  # fmt: skip
        for i, k in cells:
            path.addRect(
                skia.Rect.MakeXYWH(
                    x + i * size - size / 2, y + k * size - size / 2, size + 0.5, size + 0.5
                )
            )
        return skia.Simplify(path)

    def draw(self, canvas: Any, t: float) -> None:
        part = min(1.0, t / max(self.duration_s * 0.8, 1.5))
        count = part * (len(self.points) - 1)
        index = min(int(count), len(self.points) - 2)
        head = self.points[index] + (self.points[index + 1] - self.points[index]) * (count - index)
        canvas.clear(colour(self.water))
        canvas.save()
        zoom = 1.32 + 0.05 * np.sin(t * 0.5)
        canvas.translate(WIDTH / 2, HEIGHT * 0.38)
        canvas.rotate(4 * np.sin(t * 0.35))
        canvas.scale(zoom, zoom)
        # The old corners stay out of view.
        cx = np.clip(head[0], 430, WIDTH - 430)
        canvas.translate(-cx, -np.clip(head[1], 700, HEIGHT - 700))
        line = skia.Paint(
            AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=7, Color=colour(self.ink)
        )
        for blob in self.blobs:
            canvas.save()
            canvas.translate(12, 18)
            canvas.drawPath(blob, skia.Paint(AntiAlias=True, Color=colour(self.ink, 0.25)))
            canvas.restore()
            canvas.drawPath(blob, skia.Paint(AntiAlias=True, Color=colour(self.land)))
            canvas.drawPath(blob, line)
        for x, y, kind in self.marks:
            self._mark(canvas, x, y + 4 * np.sin(t * 1.5 + x), kind)
        path = skia.Path()
        path.moveTo(*self.points[0])
        for p in self.points[1 : index + 1]:
            path.lineTo(*p)
        path.lineTo(*head)
        route = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=15, Color=colour(rgb("d62839")),
                           StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join,
                           PathEffect=skia.DashPathEffect.Make([30, 28], 0))  # fmt: skip
        canvas.drawPath(path, route)
        ex, ey = self.points[-1]
        cross = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=24, Color=colour(rgb("d62839")),
                           StrokeCap=skia.Paint.kRound_Cap)  # fmt: skip
        size = 46 * (1 + (0.12 * np.sin(t * 6) if part >= 1 else 0))
        canvas.drawLine(ex - size, ey - size, ex + size, ey + size, cross)
        canvas.drawLine(ex + size, ey - size, ex - size, ey + size, cross)
        self._pin(canvas, head[0], head[1] - 10 * abs(np.sin(t * 5)))
        canvas.restore()
        self._paper(canvas)

    def _mark(self, canvas: Any, x: float, y: float, kind: str) -> None:
        fill = skia.Paint(AntiAlias=True, Color=colour(mix(self.look.ground2, self.ink, 0.25)))
        line = skia.Paint(
            AntiAlias=True,
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=5,
            Color=colour(self.ink, 0.75),
        )
        if kind == "tree":
            canvas.drawRect(
                skia.Rect.MakeXYWH(x - 5, y, 10, 26), skia.Paint(Color=colour(self.ink))
            )
            for i in range(3):
                canvas.drawRect(
                    skia.Rect.MakeXYWH(x - 30 + i * 9, y - 10 - i * 17, 60 - i * 18, 18), fill
                )
        elif kind == "hill":
            path = skia.Path()
            path.addPoly(
                [skia.Point(x - 44, y + 24), skia.Point(x, y - 38), skia.Point(x + 44, y + 24)],
                True,
            )
            canvas.drawPath(
                path, skia.Paint(AntiAlias=True, Color=colour(mix(self.paper, self.ink, 0.3)))
            )
            canvas.drawPath(path, line)
        else:
            path = skia.Path()
            path.moveTo(x - 40, y)
            path.quadTo(x - 20, y - 20, x, y)
            path.quadTo(x + 20, y + 20, x + 40, y)
            line.setAlphaf(0.4)
            canvas.drawPath(path, line)

    def _pin(self, canvas: Any, x: float, y: float) -> None:
        value = self.look.accents[0]
        canvas.drawOval(
            skia.Rect.MakeXYWH(x - 26, y - 8, 52, 18),
            skia.Paint(AntiAlias=True, Color=skia.Color(0, 0, 0, 70)),
        )
        path = skia.Path()
        path.moveTo(x, y)
        path.cubicTo(x - 14, y - 40, x - 46, y - 58, x - 46, y - 92)
        path.arcTo(skia.Rect.MakeXYWH(x - 46, y - 138, 92, 92), 180, 180, False)
        path.cubicTo(x + 46, y - 58, x + 14, y - 40, x, y)
        canvas.drawPath(path, skia.Paint(AntiAlias=True, Color=colour(value)))
        canvas.drawCircle(x, y - 92, 19, skia.Paint(AntiAlias=True, Color=colour(WHITE)))

    def _paper(self, canvas: Any) -> None:
        """The colour and stains of old paper, over everything."""
        paint = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kMultiply)
        paint.setColor(colour(mix(WHITE, self.paper, 0.4)))
        canvas.drawPaint(paint)
        for x, y, size, strength in self.spots:
            r = 60 + 240 * size
            shader = skia.GradientShader.MakeRadial(
                skia.Point(x * WIDTH, y * HEIGHT), r, [colour(self.ink, 0.10 * strength), colour(self.ink, 0)])  # fmt: skip
            canvas.drawCircle(x * WIDTH, y * HEIGHT, r, skia.Paint(Shader=shader))
