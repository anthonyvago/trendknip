"""People, trees, houses, and things, made of boxes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .look import Look, Rgb, mix, rgb
from .world import Boxes, turn

SKINS = ("f2c9a0", "e0ac7e", "c68642", "8d5524", "5c3a21", "ffdbc4")
HAIR = ("2b1d14", "5a3825", "a5682a", "d8b26e", "1b1b2f", "b7410e")
#: Clothes have their own colours, so somebody looks the same in every scene of a video.
JACKETS = ("e4572e", "2e86ab", "f2b134", "3bb273", "8e5bd0", "e15a97", "f4f1ea", "2bb3a3")
TROUSERS = ("2b3252", "4a4e69", "5b4636", "3a5a50", "6b3f5c")
WHITE, BLACK = rgb("fafafa"), rgb("1d1b26")


@dataclass(frozen=True)
class Outfit:
    skin: Rgb
    hair: Rgb
    jacket: Rgb
    trousers: Rgb
    shoes: Rgb
    bag: Rgb | None
    #: 0 short, 1 long, 2 cap, 3 hood
    head: int


def outfit(rng: np.random.Generator, used: Outfit | None = None) -> Outfit:
    """Clothes for one person, clearly different from those of ``used``."""
    colours = [rgb(text) for text in JACKETS]
    colours = [c for c in colours if used is None or not np.array_equal(c, used.jacket)]
    first, second = (colours[i] for i in rng.permutation(len(colours))[:2])
    styles = [s for s in range(4) if used is None or s != used.head]
    return Outfit(
        skin=rgb(SKINS[int(rng.integers(len(SKINS)))]),
        hair=rgb(HAIR[int(rng.integers(len(HAIR)))]),
        jacket=first,
        trousers=rgb(TROUSERS[int(rng.integers(len(TROUSERS)))]),
        shoes=mix(WHITE, second, 0.15),
        bag=second if rng.random() < 0.6 else None,
        head=int(rng.choice(styles)),
    )


def person(who: Outfit, pose: str, t: float, *, mouth: bool = False) -> Boxes:
    """A figure about 1.75 high with its feet on the ground, looking towards +z."""
    b = Boxes()
    swing = lean = bob = 0.0
    arms = [0.0, 0.0]
    legs = [0.0, 0.0]
    spread = 0.06
    if pose == "run":
        swing = np.sin(t * 11)
        legs, arms = [swing * 0.95, -swing * 0.95], [-swing * 1.1, swing * 1.1]
        lean, bob = 0.16, abs(np.cos(t * 11)) * 0.09
    elif pose == "walk":
        swing = np.sin(t * 6)
        legs, arms = [swing * 0.5, -swing * 0.5], [-swing * 0.45, swing * 0.45]
        bob = abs(np.cos(t * 6)) * 0.035
    elif pose == "jump":
        legs, arms, lean, spread = [-0.9, 0.5], [-2.6, -2.3], 0.05, 0.22
    elif pose == "sit":
        legs, arms = [-1.5, -1.5], [-1.05 + 0.05 * np.sin(t * 9), -1.05 + 0.05 * np.sin(t * 8 + 1)]
        bob = -0.42
    elif pose == "talk":
        arms = [-0.55 + 0.5 * np.sin(t * 3.1), 0.05 * np.sin(t * 2)]
        bob = 0.012 * np.sin(t * 3)
    elif pose == "cheer":
        arms, bob = [-2.8 + 0.25 * np.sin(t * 9)] * 2, abs(np.sin(t * 5)) * 0.16
        spread = 0.25
    elif pose == "sad":
        arms, lean, bob = [0.1, 0.1], 0.14, 0.008 * np.sin(t * 1.5)
    else:
        arms, bob = [0.06 * np.sin(t * 1.7)] * 2, 0.012 * np.sin(t * 2)

    hip, shoulder = 0.56 + bob, 1.06 + bob
    for side, angle in zip((-1, 1), legs, strict=True):
        pivot = (side * 0.125, hip, 0)
        around = turn(0, angle)
        b.add(
            (side * 0.125, hip - 0.2, 0),
            (0.21, 0.42, 0.24),
            who.trousers,
            rotation=around,
            around=pivot,
        )
        b.add(
            (side * 0.125, hip - 0.49, 0.03),
            (0.22, 0.15, 0.32),
            who.shoes,
            rotation=around,
            around=pivot,
        )
    body = turn(0, lean)
    foot = (0, hip, 0)
    b.add((0, hip + 0.27, 0), (0.48, 0.56, 0.29), who.jacket, rotation=body, around=foot)
    b.add((0, hip + 0.03, 0), (0.49, 0.08, 0.30), who.jacket * 0.75, rotation=body, around=foot)
    if who.bag is not None and pose != "sit":
        b.add((0, hip + 0.32, -0.23), (0.36, 0.42, 0.18), who.bag, rotation=body, around=foot)
        b.add((0, hip + 0.24, -0.34), (0.24, 0.2, 0.06), who.bag * 0.85, rotation=body, around=foot)
    for side, angle in zip((-1, 1), arms, strict=True):
        joint = (side * 0.31, shoulder, lean * 0.45)
        around = turn(0, angle, side * spread)
        b.add(
            (side * 0.31, shoulder - 0.17, lean * 0.45),
            (0.155, 0.4, 0.2),
            who.jacket * 0.92,
            rotation=around,
            around=joint,
        )
        b.add(
            (side * 0.31, shoulder - 0.42, lean * 0.45),
            (0.14, 0.13, 0.17),
            who.skin,
            rotation=around,
            around=joint,
        )
    # A large head reads well on a small screen.
    head = body @ turn(0.06 * np.sin(t * 1.3), -lean * 0.6 if pose != "sad" else 0.25)
    y = hip + 0.86
    parts: list[tuple[Any, Any, Rgb, float]] = [((0, y, 0.02), (0.56, 0.52, 0.5), who.skin, 0.0)]
    for side in (-1, 1):
        blink = 0.02 if (t * 0.4 + 0.1) % 1 < 0.03 else 0.11
        parts.append(((side * 0.125, y - 0.01, 0.275), (0.075, blink, 0.02), BLACK, 0.16))
    opened = 0.03 + (0.06 * abs(np.sin(t * 13)) if mouth else 0)
    parts.append(((0, y - 0.15, 0.275), (0.13, opened, 0.02), rgb("8c3b3b"), 0.16))
    if who.head == 2:
        parts += [((0, y + 0.27, 0), (0.6, 0.16, 0.56), who.jacket * 0.9, 0.1),
                  ((0, y + 0.21, 0.36), (0.52, 0.05, 0.22), who.jacket * 0.75, 0.12)]  # fmt: skip
        parts.append(((0, y + 0.02, -0.21), (0.6, 0.36, 0.14), who.hair, 0))
    elif who.head == 3:
        hood = who.jacket * 0.88
        parts += [((0, y + 0.29, -0.02), (0.64, 0.1, 0.56), hood, 0.1), ((0, y, -0.27), (0.64, 0.58, 0.1), hood, 0),
                  ((-0.3, y, -0.05), (0.07, 0.56, 0.44), hood, 0.05), ((0.3, y, -0.05), (0.07, 0.56, 0.44), hood, 0.05)]  # fmt: skip
    else:
        long = 0.34 if who.head == 1 else 0.12
        parts += [((0, y + 0.28, -0.01), (0.61, 0.13, 0.56), who.hair, 0.1),
                  ((0, y + 0.1 - long / 2, -0.25), (0.61, 0.3 + long, 0.1), who.hair, 0),
                  ((0.14, y + 0.2, 0.265), (0.32, 0.1, 0.06), who.hair, 0.14)]  # fmt: skip
        parts += [
            ((s * 0.29, y + 0.12 - long / 2, -0.06), (0.06, 0.24 + long, 0.36), who.hair, 0.05)
            for s in (-1, 1)
        ]
    for centre, size, value, lift in parts:
        b.add(centre, size, value, rotation=head, around=(0, hip + 0.58, 0), lift=lift)
    return b


def tree(rng: np.random.Generator, look: Look, kind: str = "round") -> Boxes:
    b = Boxes()
    leaf = mix(look.ground2, look.ground, float(rng.random())) * (0.85 + 0.3 * rng.random())
    height = 0.9 + rng.random() * 0.7
    b.add((0, height / 2, 0), (0.24, height, 0.24), rgb("7a5236"))
    if kind == "pine":
        for i in range(4):
            size = 1.5 - i * 0.36
            b.add((0, height + 0.05 + i * 0.42, 0), (size, 0.36, size), leaf * (0.85 + 0.08 * i))
    else:
        b.add((0, height + 0.45, 0), (1.3, 0.9, 1.3), leaf)
        b.add((0.1, height + 1.05, -0.05), (0.85, 0.45, 0.85), leaf * 1.08)
        b.add((0.55, height + 0.3, 0.45), (0.5, 0.5, 0.5), leaf * 0.94)
    return b


def house(rng: np.random.Generator, look: Look, *, lit: bool) -> Boxes:
    b = Boxes()
    wall = mix(WHITE, look.accents[int(rng.integers(len(look.accents)))], 0.35 * rng.random())
    roof = look.accents[int(rng.integers(len(look.accents)))] * 0.8
    w, d, h = 1.8 + rng.random(), 1.7 + rng.random() * 0.6, 1.2 + rng.random() * 0.9
    b.add((0, h / 2, 0), (w, h, d), wall)
    for i in range(4):
        part = 1.12 - i * 0.27
        b.add((0, h + 0.11 + i * 0.22, 0), (w * part, 0.22, d * 1.1), roof * (1 + 0.04 * i))
    glass, shine = (rgb("ffd98a"), 0.9) if lit else (rgb("9fd3ee"), 0.15)
    for side in (-1, 1):
        for x in (-0.28, 0.28):
            b.add((x * w, h * 0.6, side * (d / 2 + 0.01)), (0.36, 0.4, 0.04), glass, shine=shine)
        b.add((side * (w / 2 + 0.01), h * 0.6, 0), (0.04, 0.4, 0.45), glass, shine=shine)
    b.add((0, 0.36, -d / 2 - 0.02), (0.38, 0.72, 0.05), roof * 0.7)
    b.add((w * 0.28, h + 0.8, d * 0.2), (0.24, 0.7, 0.24), rgb("8b6b61"))
    return b


def cloud(rng: np.random.Generator) -> Boxes:
    b = Boxes()
    b.add((0, 0, 0), (3.4, 0.7, 1.6), WHITE)
    b.add((-0.4, 0.55, 0.1), (1.7, 0.6, 1.1), WHITE)
    b.add((1.9, -0.05, 0.1), (1.2 + rng.random(), 0.45, 1.0), WHITE)
    b.add((-2.0, -0.08, -0.1), (1.0 + rng.random(), 0.4, 1.0), WHITE)
    return b
