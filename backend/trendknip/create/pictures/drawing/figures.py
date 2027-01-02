"""People, trees, houses, and things, made of boxes."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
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
    #: As ``Character.head`` and ``Character.face`` in create/look.py.
    head: str
    face: str = "plain"
    size: float = 1.0
    #: What the story makes them feel: a mood, "surprised", "plain", or nothing special.
    feeling: str = ""


class Cast:
    """Who plays in a video: the characters of the user first, then new people."""

    def __init__(
        self,
        rng: np.random.Generator,
        characters: Sequence[dict[str, Any]] = (),
        feeling: str = "",
        colours: Sequence[Rgb] = (),
    ) -> None:
        """``colours`` of the look that the user chose, for the clothes of new people."""
        self._colours = colours
        self._feeling = feeling
        self._rng = rng
        self._chosen = [_dressed(character) for character in characters]
        self._before: Outfit | None = None

    def next(self) -> Outfit:
        who = (
            self._chosen.pop(0) if self._chosen else outfit(self._rng, self._before, self._colours)
        )
        self._before = who
        return replace(who, feeling=self._feeling)


def _dressed(character: dict[str, Any]) -> Outfit:
    bag = character["bag"]
    return Outfit(
        skin=rgb(character["skin"]),
        hair=rgb(character["hair_colour"]),
        jacket=rgb(character["jacket"]),
        trousers=rgb(character["trousers"]),
        shoes=rgb(character["shoes"]),
        bag=rgb(bag) if bag else None,
        head=character["head"],
        face=character["face"],
        size=character["size"],
    )


HEADS = ("short", "long", "curly", "ponytail", "cap", "beanie", "hood")
FACES = ("plain", "smile", "smile", "glasses", "freckles")


def outfit(
    rng: np.random.Generator, used: Outfit | None = None, chosen: Sequence[Rgb] = ()
) -> Outfit:
    """Clothes for one person, clearly different from those of ``used``."""
    # A look can have a single colour, so lighter and darker ones of it count as well.
    colours = [rgb(text) for text in JACKETS]
    if chosen:
        colours = [*chosen, *(mix(c, WHITE, 0.45) for c in chosen), *(c * 0.6 for c in chosen)]
    colours = [c for c in colours if used is None or not np.array_equal(c, used.jacket)]
    first, second = (colours[i] for i in rng.permutation(len(colours))[:2])
    styles = [s for s in HEADS if used is None or s != used.head]
    return Outfit(
        skin=rgb(SKINS[int(rng.integers(len(SKINS)))]),
        hair=rgb(HAIR[int(rng.integers(len(HAIR)))]),
        jacket=first,
        trousers=rgb(TROUSERS[int(rng.integers(len(TROUSERS)))]),
        shoes=mix(WHITE, second, 0.15),
        bag=second if rng.random() < 0.6 else None,
        head=styles[int(rng.integers(len(styles)))],
        face=FACES[int(rng.integers(len(FACES)))],
        size=0.92 + 0.14 * float(rng.random()),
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
        # Both hands help, but never at the same moment.
        arms = [-0.95 + 0.6 * np.sin(t * 4.3), -0.5 + 0.55 * np.sin(t * 3.1 + 2)]
        bob, lean = 0.02 * np.sin(t * 4.3), 0.05 + 0.05 * np.sin(t * 2.1)
        spread = 0.16
    elif pose == "cheer":
        arms, bob = [-2.8 + 0.25 * np.sin(t * 9)] * 2, abs(np.sin(t * 5)) * 0.16
        spread = 0.25
    elif pose == "look":
        lean, arms = 0.2 + 0.05 * np.sin(t * 1.8), [0.15, -0.35]
    elif pose == "amazed":
        lean, spread = -0.08, 0.35 + 0.05 * np.sin(t * 7)
        arms, bob = [-0.35, -0.35], 0.02 * abs(np.sin(t * 7))
    elif pose == "reach":
        lean, arms = 0.16, [0.1, -1.45 + 0.08 * np.sin(t * 6)]
    elif pose == "point":
        lean, arms, spread = 0.04, [0.05, -1.62 + 0.1 * np.sin(t * 5)], 0.08
    elif pose == "bend":
        lean, arms, legs = 0.85, [-1.25, -1.25], [-0.25, 0.1]
    elif pose == "hold":
        arms, spread, bob = [-2.95, -2.95], -0.12, 0.03 * abs(np.sin(t * 5))
    elif pose == "stop":
        lean, arms, legs, spread = -0.2, [-0.7, -0.5], [-0.55, 0.35], 0.75
    elif pose == "fall":
        arms = [-2.4 + 0.7 * np.sin(t * 15), -2.4 + 0.7 * np.sin(t * 15 + 2)]
        legs, spread = [0.7 * np.sin(t * 13), -0.7 * np.sin(t * 13)], 0.6
    elif pose == "lie":
        arms, legs, spread = [-2.7, -2.4], [0.1, -0.15], 0.3
    elif pose == "sit_sad":
        legs, arms, bob, lean = [-1.45, -1.2], [-0.75, -0.75], -0.4, 0.2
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
    # Leaning takes the shoulders and the head along.
    moved = (np.array((0, 0.5, 0)) @ body.T) - np.array((0, 0.5, 0))
    for side, angle in zip((-1, 1), arms, strict=True):
        joint = np.array((side * 0.31, shoulder, 0)) + moved
        around = turn(0, angle, side * spread)
        upper, hand = joint - (0, 0.17, 0), joint - (0, 0.42, 0)
        b.add(upper, (0.155, 0.4, 0.2), who.jacket * 0.92, rotation=around, around=joint)
        b.add(hand, (0.14, 0.13, 0.17), who.skin, rotation=around, around=joint, shine=0.2)
    # A large head reads well on a small screen.
    nod = {
        "sad": 0.25,
        "sit_sad": 0.3,
        "look": 0.08,
        "bend": -0.2,
        "hold": -0.3,
        "stop": 0.1,
        "point": 0,
        "amazed": -0.32,
        "talk": 0.13 * np.sin(t * 5.2),
        "stand": 0.09 * max(0.0, np.sin(t * 2.6)),
    }
    aside = 0.2 * np.sin(t * 2.3) if pose == "talk" else 0.06 * np.sin(t * 1.3)
    head = body @ turn(aside, nod.get(pose, -lean * 0.6))
    y = hip + 0.83
    parts: list[_Part] = [((0, y, 0.02), (0.56, 0.52, 0.5), who.skin, 0.0, FACE_LIGHT)]
    for side in (-1, 1):
        # White around the eye, so it can be seen in every skin colour.
        opened = 0.2 if (t * 0.4 + 0.1) % 1 < 0.03 else 1.0
        x = side * 0.125
        parts.append(((x, y, 0.272), (0.12, 0.13 * opened, 0.02), WHITE, 0.15, 0.75))
        parts.append(((x, y - 0.005, 0.28), (0.07, 0.1 * opened, 0.02), BLACK, 0.17, 0))
    parts += _face(
        who, y, abs(np.sin(t * 13)) if mouth else 0.0, sad=pose in ("sad", "sit_sad", "lie")
    )
    parts += _head(who, y)
    for centre, size, value, lift, shine in parts:
        neck = np.array((0, hip + 0.56, 0)) + moved * 1.1
        b.add(
            np.asarray(centre) + moved * 1.1,
            size,
            value,
            rotation=head,
            around=neck,
            lift=lift,
            shine=shine,
        )
    if who.size == 1:
        return b
    sized = Boxes()
    sized.add_group(b, (0, 0, 0), scale=who.size)
    return sized


#: Place, size, colour, how far to the front, and how much light of its own.
_Part = tuple[Any, Any, Rgb, float, float]
#: A face has to be readable in the dark as well.
FACE_LIGHT = 0.45


#: Mouth: corners up or down, and how far it is open. Brows: how high the inner and the
#: outer end are.
_LOOKS: dict[str, tuple[int, float, tuple[float, float]]] = {
    "plain": (0, 0.0, (0.0, 0.0)),
    "calm": (0, 0.0, (0.0, 0.0)),
    "happy": (1, 0.0, (0.015, 0.01)),
    "exciting": (1, 0.05, (0.03, 0.03)),
    "tense": (-1, 0.045, (0.045, -0.005)),
    "sad": (-1, 0.0, (0.045, -0.015)),
    "mysterious": (0, 0.0, (0.0, 0.03)),
    "surprised": (0, 0.09, (0.05, 0.05)),
}


def _face(who: Outfit, y: float, talking: float, *, sad: bool) -> list[_Part]:
    feeling = "sad" if sad else who.feeling or ("happy" if who.face == "smile" else "plain")
    corners, opened, (inner, outer) = _LOOKS.get(feeling, _LOOKS["plain"])
    dark = float(who.skin @ np.array((0.3, 0.59, 0.11))) < 0.42
    lips = rgb("e08a80") if dark else rgb("9c3f3f")
    parts: list[_Part] = [
        (
            (0, y - 0.15, 0.275),
            (0.13 - 0.5 * opened, 0.03 + max(opened, 0.06 * talking), 0.02),
            lips,
            0.16,
            0.4,
        )
    ]
    if corners:
        height = y - 0.15 + 0.02 * corners
        parts += [
            ((s * 0.08, height, 0.275), (0.035, 0.04, 0.02), lips, 0.16, 0.4) for s in (-1, 1)
        ]
    if feeling not in ("plain", "calm"):
        # Two steps make a slant. On dark skin they are lighter than the hair can be.
        brow = mix(who.skin, WHITE, 0.45) if dark else who.hair * 0.8
        for s in (-1, 1):
            for x, up in ((0.09, inner), (0.16, outer)):
                parts.append(
                    ((s * x, y + 0.105 + up, 0.275), (0.075, 0.026, 0.02), brow, 0.17, 0.3)
                )
    if who.face == "glasses":
        frame = rgb("30303c")
        for s in (-1, 1):
            x = s * 0.125
            parts += [
                ((x, y + v, 0.285), (0.18, 0.022, 0.03), frame, 0.18, 0.4) for v in (-0.085, 0.075)
            ]
            parts += [
                ((x + h, y - 0.005, 0.285), (0.022, 0.18, 0.03), frame, 0.18, 0.4)
                for h in (-0.085, 0.085)
            ]
        parts.append(((0, y + 0.02, 0.285), (0.07, 0.022, 0.03), frame, 0.18, 0.4))
    elif who.face == "freckles":
        spots = (
            (-0.2, -0.08),
            (-0.16, -0.11),
            (-0.12, -0.075),
            (0.2, -0.08),
            (0.16, -0.11),
            (0.12, -0.075),
        )
        parts += [
            ((x, y + v, 0.273), (0.022, 0.022, 0.02), who.skin * 0.72, 0.15, FACE_LIGHT)
            for x, v in spots
        ]
    return parts


def _head(who: Outfit, y: float) -> list[_Part]:
    hair, cloth = who.hair, who.jacket * 0.88
    if who.head == "none":
        return []
    if who.head == "hood":
        return [
            ((0, y + 0.29, -0.02), (0.64, 0.1, 0.56), cloth, 0.1, 0),
            ((0, y, -0.27), (0.64, 0.58, 0.1), cloth, 0, 0),
            *(((s * 0.3, y, -0.05), (0.07, 0.56, 0.44), cloth, 0.05, 0) for s in (-1, 1)),
        ]
    if who.head == "cap":
        return [
            ((0, y + 0.27, 0), (0.6, 0.16, 0.56), cloth, 0.1, 0),
            ((0, y + 0.21, 0.36), (0.52, 0.05, 0.22), cloth * 0.85, 0.12, 0),
            ((0, y + 0.02, -0.21), (0.6, 0.36, 0.14), hair, 0, 0),
        ]
    if who.head == "beanie":
        return [
            ((0, y + 0.31, -0.01), (0.56, 0.2, 0.52), cloth, 0.1, 0),
            ((0, y + 0.2, 0), (0.62, 0.12, 0.58), cloth * 0.82, 0.12, 0),
            ((0, y + 0.46, 0), (0.15, 0.13, 0.15), WHITE, 0.14, 0),
            ((0, y - 0.02, -0.23), (0.6, 0.32, 0.12), hair, 0, 0),
        ]
    if who.head == "curly":
        parts: list[_Part] = [((0, y + 0.27, -0.03), (0.62, 0.18, 0.56), hair, 0.08, 0)]
        for i in range(9):
            place = (-0.24 + 0.24 * (i % 3), y + 0.37, -0.22 + 0.2 * (i // 3))
            parts.append((place, (0.2, 0.14, 0.18), hair * (0.92 + 0.07 * (i % 2)), 0.1, 0))
        for s in (-1, 1):
            parts += [
                (
                    (s * 0.32, y + 0.16 - 0.17 * k, -0.08),
                    (0.13, 0.16, 0.34),
                    hair * (1 - 0.06 * k),
                    0.05,
                    0,
                )
                for k in range(2)
            ]
        return [*parts, ((0, y + 0.05, -0.28), (0.6, 0.42, 0.14), hair, 0, 0)]
    long = 0.34 if who.head == "long" else 0.12
    parts = [
        ((0, y + 0.28, -0.01), (0.61, 0.13, 0.56), hair, 0.1, 0),
        ((0, y + 0.1 - long / 2, -0.25), (0.61, 0.3 + long, 0.1), hair, 0, 0),
        ((0.14, y + 0.2, 0.265), (0.32, 0.1, 0.06), hair, 0.14, 0),
        *(
            ((s * 0.29, y + 0.12 - long / 2, -0.06), (0.06, 0.24 + long, 0.36), hair, 0.05, 0)
            for s in (-1, 1)
        ),
    ]
    if who.head == "ponytail":
        parts += [
            ((0, y + 0.37, -0.2), (0.18, 0.1, 0.18), cloth, 0.12, 0),
            ((0, y + 0.47, -0.3), (0.26, 0.17, 0.34), hair, 0.12, 0),
            ((0, y + 0.14, -0.42), (0.22, 0.5, 0.14), hair, 0.02, 0),
        ]
    return parts


def birds(b: Boxes, place: Any, t: float, count: int = 7) -> None:
    """A flock that flies up in the first second."""
    x, y, z = place
    for i in range(count):
        begin = t - 0.12 - 0.07 * i
        if not 0 < begin < 5:
            continue
        way = i * 2.4
        spot = (x + (1.1 + np.cos(way)) * begin * 1.6, y + 2.2 * begin + 0.2 * np.sin(begin * 5 + i),
                z + np.sin(way) * begin * 1.5)  # fmt: skip
        flap = 0.75 * np.sin(begin * 17 + i)
        b.add(spot, (0.09, 0.08, 0.26), WHITE, shine=0.4)
        for side in (-1, 1):
            wing = (spot[0] + side * 0.16, spot[1], spot[2])
            b.add(
                wing,
                (0.3, 0.03, 0.15),
                WHITE,
                rotation=turn(0, 0, side * flap),
                around=spot,
                shine=0.4,
            )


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
