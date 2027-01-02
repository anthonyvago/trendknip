"""A scene that is put together: a place, things in it, and somebody who does something."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import skia

from ..base import Setting
from ..figures import WHITE, Cast, birds, cloud, person, tree
from ..look import HEIGHT, WIDTH, Look, Rgb, at_time, colour, glow, mix, rgb, sky, smooth
from ..world import Boxes, Camera, Light, Solid, draw, shadow, shine_at, turn
from .course import Course
from .indoors import Corridor, Room
from .outside import Forest, Meeting, Street, Tower, rain, snow
from .things import FLOOR, THINGS, Space, Thing

FONT = Path(__file__).parents[4] / "assets" / "fonts" / "Anton-Regular.ttf"

COLOURS = {
    "red": "e0383e", "orange": "f28a2a", "yellow": "f5cf2f", "gold": "f2b21d", "green": "35b25a",
    "blue": "3178d6", "purple": "8b4fd0", "pink": "f277b0", "brown": "95613a", "black": "2b2b35",
    "white": "f4f4f0", "grey": "8d929c",
}  # fmt: skip

#: How large a thing is next to a person, and how high it floats.
SIZES: dict[str, tuple[float, float]] = {
    "door": (0.98, 0), "sign": (0.95, 0), "chest": (0.72, 0), "key": (0.85, 0.35),
    "coins": (0.75, 0), "trophy": (0.78, 0.25), "phone": (0.72, 0.35), "letter": (0.8, 0.35),
    "gift": (0.72, 0), "heart": (0.82, 0.25), "button": (0.85, 0), "light": (1.0, 0),
    "flag": (1.0, 0), "portal": (1.05, 0), "clock": (0.95, 0.1), "crown": (0.75, 0.55),
    "wall": (1.0, 0), "gap": (1.0, 0), "fire": (0.95, 0), "crystal": (0.95, 0),
    "creature": (0.85, 0), "robot": (0.85, 0), "shelf": (0.95, 0), "bear": (0.8, 0), "block": (0.8, 0.25),
    "photo": (0.85, 0.35), "camera": (0.72, 0.4),
}  # fmt: skip
#: Small enough to be picked up.
LOOSE = (
    *("key", "coins", "trophy", "phone", "letter", "gift", "heart", "crown", "clock", "bear"),
    *("photo", "camera"),
)
SHINING = (
    "key",
    "trophy",
    "portal",
    "light",
    "fire",
    "crown",
    "heart",
    "coins",
    "crystal",
    "block",
)
#: A scene longer than this gets a second view.
CUT_FROM_S = 3.2
#: From here to there somebody runs past.
RUN = 2.35
#: When somebody who comes in reaches the thing.
ARRIVES_S = 0.85


@dataclass
class Step:
    """Where somebody is, and how."""

    x: float
    z: float = 0.0
    y: float = 0.0
    facing: float = float(np.pi)
    pose: str = "stand"
    pitch: float = 0.0


class Meadow(Setting):
    """Grass, sand, or the ground of a moon, with something far away behind it."""

    name = "hills"
    description = "an open place outside"
    kind = "hills"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        sand, dust = mix(rgb("f0dca4"), look.sun, 0.2), mix(rgb("9b98b5"), look.haze, 0.25)
        for i in range(-14, 15):
            for k in range(-6, 26):
                value = mix(look.ground, look.ground2, float(rng.random()))
                if self.kind == "beach":
                    if k > 5:
                        continue
                    value = sand * (0.95 + 0.08 * rng.random())
                elif self.kind == "space":
                    value = dust * (0.85 + 0.2 * rng.random())
                elif self.details.snow:
                    value = rgb("eef4fb") * (0.95 + 0.05 * rng.random())
                rise = 0.12 * rng.random() if abs(i) > 4 or k > 3 else 0.0
                b.add((i, rise / 2 - 0.1, k), (1, 0.2 + rise, 1), value, flat=rise == 0)
        if self.kind == "hills":
            for i in range(26):
                x, z = -20 + i * 1.7, 24 + 5 * rng.random()
                high = 2 + 7 * abs(np.sin(i * 0.5 + rng.random())) * rng.random()
                for step in range(int(high)):
                    wide = 5.4 * (1 - step / (high + 1))
                    peak = WHITE if step > 4 else mix(look.ground2, look.haze, 0.45)
                    b.add((x, step + 0.5, z), (wide, 1, wide), peak)
            for _ in range(16):
                x, z = rng.uniform(-12, 12), rng.uniform(5, 20)
                b.add_group(
                    tree(rng, look, str(rng.choice(("pine", "round")))),
                    (x, 0, z),
                    scale=1.2 + rng.random(),
                )
        elif self.kind == "beach":
            for x in (-5.2, 5.6):
                self._palm(b, x + rng.random(), 3.4 + rng.random())
        else:
            for _ in range(24):
                way, far = rng.uniform(0, 3.14), rng.uniform(5, 16)
                size = 0.4 + 1.8 * rng.random()
                b.add((np.cos(way) * far, size * 0.25, np.sin(way) * far), (size, size, size), dust * 0.8,
                      rotation=turn(rng.random() * 3, rng.random()))  # fmt: skip
        if self.kind != "space":
            for _ in range(6):
                place = (rng.uniform(-15, 15), rng.uniform(7, 13), rng.uniform(20, 28))
                b.add_group(cloud(rng), place, scale=1.2)
        self.static = b.frozen()
        self.drops = rng.random((150, 4))
        self.water = mix(rgb("2c9fd0"), look.sky_top, 0.35)
        self.high = float(rng.uniform(0.1, 0.17))
        if self.kind == "space":
            self.sky = Space(
                rng, replace(look, dark=True), self.duration_s, self.details, self.cast
            )

    def _palm(self, b: Boxes, x: float, z: float) -> None:
        for i in range(7):
            b.add(
                (x + 0.07 * i * i * 0.3, 0.3 + i * 0.55, z),
                (0.34, 0.58, 0.34),
                rgb("9a6b43") * (1 - 0.05 * (i % 2)),
            )
        top = (x + 0.75, 4.1, z)
        for i in range(7):
            around = turn(i * 0.9, 0.35)
            b.add(
                (top[0], top[1], top[2] + 0.95),
                (0.5, 0.1, 1.9),
                rgb("3fae5a") * (0.85 + 0.05 * i),
                rotation=around,
                around=top,
            )

    def draw(self, canvas: Any, t: float) -> None:
        self.backdrop(canvas, self.camera((0, 1.7, -4.6), (0, 1.1, 0), 0.92), t, Boxes())

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look, far = self.look, Boxes()
        light = Light((-0.45, 0.6, -0.75), 11, 44)
        if self.kind == "space":
            self.sky.backdrop_sky(canvas, t)
            look = replace(look, haze=self.sky.deep)
        else:
            sky(canvas, look, camera.horizon + 60)
            x, y = WIDTH * 0.72, HEIGHT * self.high
            glow(canvas, x, y, 620, look.sun, 0.5)
            canvas.drawCircle(
                x, y, 92, skia.Paint(AntiAlias=True, Color=colour(mix(look.sun, WHITE, 0.5)))
            )
            birds(far, (-3, 1.8, 8), t)
        if self.kind == "beach":
            for i in range(-15, 16):
                for k in range(6, 34):
                    high = 0.12 * (np.sin(i * 0.5 + t * 1.6) + np.sin(k * 0.7 - t * 2))
                    white = 0.7 if k == 6 else 0.0
                    value = mix(self.water * (0.93 + 0.1 * ((i + k) % 2)), WHITE, white)
                    far.add((i, high - 0.3, k), (1, 0.5, 1), value)
        draw(canvas, camera, self.static + far.frozen(), look, light)
        draw(canvas, camera, b.frozen(), look, light)
        if self.details.rain:
            rain(canvas, self.drops, t, mix(look.sky_low, WHITE, 0.5))
        if self.details.snow:
            snow(canvas, self.drops, t)


class Beach(Meadow):
    kind = "beach"


class Moon(Meadow):
    kind = "space"


class Inside(Setting):
    """What a cave and a library have in common: walls around, and light from somewhere."""

    name = "cave"
    description = "a closed place"

    def draw(self, canvas: Any, t: float) -> None:
        self.backdrop(canvas, self.camera((0, 1.7, -4.6), (0, 1.1, 0), 0.92), t, Boxes())

    #: Where there is light: place, size, and colour.
    lights: list[tuple[Any, float, Rgb]]
    static: Solid

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.dimmed()
        canvas.clear(colour(look.haze))
        draw(canvas, camera, self.static + b.frozen(), look, Light((-0.3, 0.6, -0.8), 7, 24))
        for n, (place, size, value) in enumerate(self.lights):
            shine_at(canvas, camera, place, size, value, 0.34 + 0.07 * np.sin(t * 1.7 + n))

    def dimmed(self) -> Look:
        return self.look


class Cave(Inside):
    def prepare(self) -> None:
        rng, look = self.rng, self.look
        self.stone = mix(rgb("6a6480"), look.ground, 0.3)
        b = Boxes()
        self.lights = []
        for i in range(-7, 8):
            for k in range(-6, 13):
                value = self.stone * (0.75 + 0.2 * rng.random())
                b.add((i, -0.1, k), (1, 0.2, 1), value, flat=True)
        # Rock on both sides, higher and closer together further away.
        for side in (-1, 1):
            for k in range(-4, 13):
                for up in range(7):
                    x = side * (3.5 - 0.12 * k - 0.28 * max(0, up - 3) ** 1.5 + 0.5 * rng.random())
                    size = 1.35 + 0.5 * rng.random()
                    b.add(
                        (x + side * 0.5, up * 0.95 + 0.3, k),
                        (size, 1.05, 1.15),
                        self.stone * (0.55 + 0.4 * rng.random()),
                    )
        for i in range(-3, 4):
            for up in range(7):
                b.add(
                    (i, up * 0.95 + 0.4, 12.5 + rng.random()),
                    (1.1, 1.0, 1),
                    self.stone * (0.4 + 0.2 * rng.random()),
                )
        for _ in range(16):
            x, z, long = rng.uniform(-2.6, 2.6), rng.uniform(1, 11), 0.5 + rng.random()
            b.add((x, 6.2 - long / 2, z), (0.34, long + 1.4, 0.34), self.stone * 0.7)
        for n in range(9):
            side, z = (-1 if n % 2 else 1), rng.uniform(0.8, 10)
            x, value = side * rng.uniform(2.3, 3.0), look.accents[n % len(look.accents)]
            for i in range(3):
                high = 0.35 + 0.5 * rng.random()
                b.add(
                    (x + 0.22 * (i - 1), high / 2, z),
                    (0.18, high, 0.18),
                    value,
                    rotation=turn(0.6, 0, 0.25 * (1 - i)),
                    shine=0.75,
                )
            self.lights.append(((x, 0.5, z), 1.7, value))
        self.static = b.frozen()

    def dimmed(self) -> Look:
        look = self.look
        cool = mix(look.ambient, rgb("8f8cc4"), 0.5)
        return replace(look, haze=self.stone * 0.22, ambient=cool, sun=look.sun * 0.35)


class Library(Inside):
    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        wood = rgb("8a5a35")
        for i in range(-5, 6):
            b.add((i * 0.9, -0.05, 1.5), (0.88, 0.1, 15), wood * (0.95 + 0.14 * (i % 2)), flat=True)
        b.add(
            (0, 0.0, 0.6),
            (3.6, 0.03, 4.4),
            mix(look.accents[0], rgb("4a2030"), 0.35),
            flat=True,
            lift=0.4,
        )
        rows = [(x, 5.4, 0.0) for x in (-3.0, -1.0, 1.0, 3.0)]
        rows += [
            (side * 3.7, z, side * np.pi / 2) for side in (-1, 1) for z in (-1.2, 0.8, 2.8, 4.8)
        ]
        for x, z, yaw in rows:
            for up in range(2):
                shelf = Boxes()
                THINGS["shelf"](shelf, look.accents[int(rng.integers(len(look.accents)))], 0)
                b.add_group(shelf, (x, up * 2.32, z), yaw, 1.02)
        self.lights = []
        for x, z in ((-1.7, 2.6), (1.7, 2.6), (0.0, 4.4)):
            b.add((x, 3.9, z), (0.05, 1.8, 0.05), rgb("3b2a20"))
            b.add((x, 2.95, z), (0.42, 0.3, 0.42), rgb("ffe2a0"), shine=1)
            self.lights.append(((x, 2.9, z), 2.2, rgb("ffcf7a")))
        self.static = b.frozen()

    def dimmed(self) -> Look:
        look = self.look
        warm = mix(look.ambient, rgb("d9b894"), 0.6)
        return replace(
            look, haze=rgb("2a1c1a"), ambient=warm, sun=mix(look.sun, rgb("ffd59a"), 0.5) * 0.55
        )


class Platform(Course):
    """A wide block of the course, with the rest of it going on behind."""

    def prepare(self) -> None:
        super().prepare()
        look, b = self.look, Boxes()
        first, second = mix(look.accents[0], look.ground, 0.3), look.accents[1]
        for i in range(-5, 6):
            for k in range(-3, 3):
                value = first if (i + k) % 2 else mix(first, WHITE, 0.12)
                b.add((i, -0.2, k), (1, 0.4, 1), value)
                b.add((i, -0.62, k), (1, 0.44, 1), second * 0.75)
        begin = self.platforms[3][0]
        rest = self.static.moved((-self.path(begin + 2) + 1.3 * self.side, 0, 4.2 - begin))
        self.static = b.frozen() + rest.where(
            (rest.corners[..., 2].min(1) > 4) | (np.abs(rest.corners[..., 0]).min(1) > 7)
        )

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        sky(canvas, look, max(300.0, camera.horizon + 200))
        shine_at(canvas, camera, (20, 27, 90), 60, look.sun, 0.55)
        light = Light(near=16, far=62)
        birds(b, (-4, 0.5, 5), t)
        draw(canvas, camera, self.static, look, light)
        draw(canvas, camera, b.frozen(), look, light)


class Plain(Thing):
    wider = 2.4


#: The class, where in it the scene plays, and how far to the side there is room.
PLACES: dict[str, tuple[type[Setting], tuple[float, float, float], float]] = {
    "course": (Platform, (0, 0, 0), 2.3),
    "tower": (Tower, (0, 0, -4.1), 2.3),
    "town": (Meeting, (0, 0, 0), 2.3),
    "room": (Room, (0, 0.05, -0.5), 1.9),
    "corridor": (Corridor, (0, 0, 2.2), 1.05),
    "street": (Street, (0, 0, 3.5), 1.7),
    "forest": (Forest, (0, 0.02, 3), 1.25),
    "hills": (Meadow, (0, 0, 0), 2.3),
    "beach": (Beach, (0, 0, 0), 2.3),
    "sea": (Beach, (0, 0, 0), 2.3),
    "space": (Moon, (0, 0, 0), 2.3),
    "cave": (Cave, (0, 0, 0), 2.0),
    "library": (Library, (0, 0, 0), 2.1),
    "plain": (Plain, (0, FLOOR, 0), 1.7),
}  # fmt: skip


class Stage(Setting):
    name = "stage"
    description = "a place with things in it, and people who do something there"

    def prepare(self) -> None:
        shows = self.details.shows or {
            "place": "plain",
            "things": [],
            "who": "one",
            "action": "stands",
        }
        rng = self.rng
        self.look = at_time(self.look, shows.get("time"))
        self.action = shows["action"]
        kind, self.origin, reach = PLACES.get(shows["place"], PLACES["plain"])
        given = list(shows["things"])
        if self.action == "falls" and shows["place"] == "course" and not given:
            given = [{"kind": "gap", "colour": None, "word": ""}]
        colour_of = [COLOURS.get(thing.get("colour") or "") for thing in given]
        inside = replace(self.details, colour=next((c for c, thing in zip(colour_of, given, strict=True)
                                                    if c and thing["kind"] == "door"), None))  # fmt: skip
        if kind is Tower:
            kind = _TowerFoot
        self.place = kind(rng, self.look, self.duration_s, inside, Cast(np.random.default_rng(0)))
        if isinstance(self.place, Street):
            self.place.cars = []
        if isinstance(self.place, Forest):
            self.origin = (self.place.path(self.origin[2]), *self.origin[1:])
        self.room = reach
        #: From which side somebody comes in.
        self.side = float(rng.choice((-1, 1)))
        self.things = self._things(given, isinstance(self.place, Tower))
        count = {"nobody": 0, "one": 1, "two": 2, "group": 3}[shows["who"]]
        if self.action == "talks" and count == 1:
            count = 2
        self.people = [self.cast.next() for _ in range(count)]
        self.shots = self._shots(shows.get("shot"))
        self.confetti = rng.random((70, 5))
        self.face = skia.Typeface.MakeFromFile(str(FONT))

    # ------------------------------------------------------------ what stands there

    def _things(self, given: Sequence[dict[str, Any]], tower: bool) -> list[_Standing]:
        found: list[_Standing] = []
        for n, thing in enumerate(given):
            kind = thing["kind"]
            size, high = SIZES[kind]
            named = COLOURS.get(thing.get("colour") or "")
            value = rgb(named) if named else self.look.accents[(n + 1) % len(self.look.accents)]
            if n == 0:
                x, z = -self.side * 0.62 * min(1.0, self.room / 1.6), 0.25
                if kind in LOOSE:
                    x, z = x * 0.7, -0.35
                if kind == "gap" or not self._count_people(given):
                    x = 0.0
            else:
                x, z = -self.side * min(1.75, self.room * 0.95), 0.75
                if found and found[0].kind == "gap":
                    x = self.side * min(1.75, self.room)
            if kind == "gap":
                z = 0.0
            if kind == "door" and tower:
                # The tower has this door itself.
                x, z = 0.0, 4.1 - 2.0
            found.append(
                _Standing(
                    kind,
                    value,
                    x,
                    z,
                    size,
                    high,
                    str(thing.get("word") or ""),
                    kind == "door" and tower,
                )
            )
        return found

    def _count_people(self, _: Any) -> bool:
        shows = self.details.shows or {}
        return shows.get("who") != "nobody"

    # ------------------------------------------------------------ who does what

    def _where(self, n: int, t: float) -> Step:
        """Everybody does the same, a little after each other and next to each other."""
        side = self.side
        thing = self.things[0] if self.things else None
        t = t - 0.22 * n
        spot = side * min(0.62, self.room * 0.55) if thing else 0.0
        if thing and thing.kind == "gap":
            spot = side * 1.25
        spot += side * 0.72 * n
        depth = 0.12 * n - 0.1
        target = np.array((thing.x, thing.z)) if thing else np.array((-side * 1.5, -1.5))
        to_thing = _facing(target[0] - spot, min(target[1] - depth, -0.25) if thing else -1.0)
        ahead = _facing(-side, -0.35)
        far = side * (self.room + 1.6)
        come = smooth(t / ARRIVES_S)
        there = Step(spot, depth, facing=to_thing)
        arriving = Step(
            far + (spot - far) * min(1.0, max(0.0, t / ARRIVES_S)), depth, facing=ahead, pose="run"
        )
        action = self.action
        if action == "runs":
            # Again and again, just out of sight in between, so there is always somebody.
            gone = (t * 3.3 + 1.2) % (2 * RUN)
            x = side * (RUN - gone)
            return Step(x, -0.75 - 0.35 * n, facing=_facing(-side, -0.12), pose="run")
        if action == "walks":
            part = min(1.0, max(0.0, (t + 0.5) / max(1.6, self.duration_s * 0.62)))
            x = far * 0.8 + (spot - far * 0.8) * part
            return Step(
                x,
                depth,
                facing=ahead if part < 1 else to_thing,
                pose="walk" if part < 1 else "stand",
            )
        if action in ("jumps", "climbs"):
            wide = 1.25 if thing and thing.kind == "gap" else 0.45
            middle = 0.0 if thing and thing.kind == "gap" else spot
            turnaround = 1.15
            n_jump, part = divmod(max(0.0, t) / turnaround, 1)
            way = 1 if int(n_jump) % 2 == 0 else -1
            hop = smooth(part * 1.45)
            x = middle + side * wide * way * (1 - 2 * hop)
            air = 4 * hop * (1 - hop)
            return Step(
                x,
                depth,
                air * 1.05,
                _facing(-side * way, -0.6),
                "jump" if 0.03 < hop < 0.97 else "stand",
            )
        if action == "falls":
            return self._falling(there, t)
        if action == "sits_sad":
            return replace(there, pose="sit_sad", facing=_facing(-side * 0.35, -1))
        if action == "talks":
            return self._talking(n, t)
        if self.details.amazed and action in ("stands", "looks", "stops", "turns"):
            up = t > 0.35
            return replace(
                there, pose="amazed" if up else "stand", facing=_facing(-side * 0.45, -1)
            )
        if action == "stands":
            return replace(there, facing=_facing(-side * 0.5, -1))
        if action == "looks":
            return replace(there, pose="look")
        if action == "cheers":
            return replace(there, pose="cheer", facing=_facing(-side * 0.3, -1))
        if action == "points":
            return replace(there, pose="point" if t > 0.25 else "stand")
        if action == "turns":
            # With the back to the viewer, and then suddenly around.
            around = smooth((t - 0.55) * 4)
            back = _facing(-side * 0.4, 1)
            return replace(
                there,
                facing=back + (np.pi - 0.3 * side - back) * around,
                pose="stop" if 0 < around < 1 else "stand",
            )
        if come < 1:
            return arriving
        since = t - ARRIVES_S
        if action == "stops":
            slide = 0.22 * side * max(0.0, 1 - since / 0.35)
            return replace(
                there,
                x=spot + slide,
                pose="stop" if since < 0.4 else "look",
                facing=ahead if since < 0.4 else to_thing,
            )
        if action == "opens":
            return replace(there, pose="reach" if since < 1.1 else "look")
        if action == "picks_up":
            return replace(
                there,
                pose="bend" if since < 0.5 else "hold",
                facing=to_thing if since < 0.5 else _facing(-side * 0.25, -1),
            )
        return there

    @property
    def _over_hole(self) -> bool:
        return self.action == "falls" and bool(self.things) and self.things[0].kind == "gap"

    def _falling(self, there: Step, t: float) -> Step:
        side = self.side
        if self._over_hole:
            # Into the hole, and back at the start: as in a game, one more try.
            t %= 1.9
            if t < 0.55:
                x = side * (1.7 - 1.3 * t)
                return Step(x, 0.0, facing=_facing(-side, -0.5), pose="run" if t < 0.3 else "stop")
            down = t - 0.55
            x = side * 0.985 * max(0.0, 1 - down / 0.35)
            sunk = 0.55 * np.sin(min(1.0, down / 0.5) * np.pi) - 5 * max(0.0, down - 0.35) ** 2
            return Step(x, 0.0, float(sunk), np.pi + down * 1.2, "fall")
        trip = min(1.0, max(0.0, (t - 0.45) / 0.38))
        x, z, ahead = there.x, there.z - 0.3, _facing(-side, -0.3)
        if t < 0.45:
            return Step(x + side * (1.5 - 3.3 * t), z, facing=ahead, pose="run")
        high = 0.45 * float(np.sin(trip * np.pi)) + 0.14 * trip
        pose = "fall" if trip < 1 else "lie"
        return Step(x - side * 0.35 * trip, z, high, ahead, pose, 1.5 * trip)

    def _talking(self, n: int, t: float) -> Step:
        count = len(self.people)
        gap = min(0.95, 1.7 * self.room / max(1, count))
        shift = self.side * 0.35 if self.things else 0.0
        x = (n - (count - 1) / 2) * gap * self.side + shift
        speaker = int((t + 0.22 * n) / 1.9) % count
        toward = -np.sign(x - shift) or 1.0
        pose = "talk" if n == speaker else "stand"
        return Step(x, 0.0, facing=_facing(toward * 0.62, -0.9), pose=pose)

    # ------------------------------------------------------------ the camera

    def _shots(self, asked: str | None) -> list[str]:
        first = asked or "wide"
        if self.details.amazed:
            return ["close"]
        if first == "behind" and self.things and self.things[0].kind in LOOSE:
            first = "wide"  # the figure would hide what it looks at
        if self.duration_s < CUT_FROM_S:
            return [first]
        other = {"wide": "close", "close": "wide", "behind": "close", "low": "close"}[first]
        # These need room.
        moving = self.action in ("runs", "falls", "walks", "jumps", "climbs")
        if other == "close" and (moving or (self.things and self.things[0].kind == "gap")):
            other = "low" if first != "low" else "wide"
        return [first, other]

    def _seen_from(self, t: float) -> Camera:
        length = self.duration_s / len(self.shots)
        n = min(int(t / length), len(self.shots) - 1)
        part = min(1.2, t / length - n)
        side = self.side
        hero = self._where(0, t) if self.people else Step(0.0)
        thing = self.things[0] if self.things else None
        limit = self.room * 0.9
        seen = float(np.clip(hero.x, -limit, limit))
        middle = (seen + thing.x) / 2 if thing and self.people else thing.x if thing else seen * 0.5
        crowd = 0.25 * max(0, len(self.people) - 1)
        narrow = 0.0 if self.room > 1.5 else 0.5
        high = max(0.0, hero.y) * 0.3
        shot = self.shots[n]
        if shot == "wide":
            eye = (
                middle * 0.5 + side * (0.75 - 0.45 * part),
                1.75,
                -4.15 - crowd + narrow + 0.35 * part,
            )
            aim, zoom = (middle * 0.85, 1.12 + high, 0.2), 0.96
        elif shot == "low":
            eye = (middle * 0.6 - side * 0.9, 0.5, -3.2 - crowd + 0.2 * part)
            aim, zoom = (middle * 0.8, 1.2 + high, 0.2), 0.9
        elif shot == "behind" and self.people:
            goal = thing.x if thing else -side * 0.4
            away = np.array((hero.x - goal, hero.z - (thing.z if thing else 3.0) - 0.6))
            away = away / max(0.01, float(np.hypot(*away))) * 2.3
            eye = (hero.x + away[0] + 0.75 * side, 1.95, hero.z + away[1])
            aim, zoom = (goal * 0.7 + hero.x * 0.3, 1.1, thing.z if thing else 2.0), 0.9
        elif self.people:
            focus = hero.x * 0.55 + (thing.x if thing else hero.x) * 0.45
            focus = float(np.clip(focus, -limit, limit))
            eye = (
                focus + side * (0.35 - 0.2 * part),
                1.5,
                -(3.0 if thing else 2.55) - crowd + 0.25 * part,
            )
            aim, zoom = (focus, 1.24 + high, 0.0), 1.0
            if self.action == "picks_up":
                eye, aim = (eye[0], 1.6, eye[2] - 0.5), (focus, 1.5, 0.0)
            if self.action == "sits_sad":
                eye, aim = (eye[0], 1.05, eye[2]), (focus, 0.72, 0.0)
        else:
            x = thing.x if thing else 0.0
            eye = (x + side * (0.6 - 0.5 * part), 1.35, -2.7 + 0.3 * part)
            aim, zoom = (x, 0.85, 0.2), 1.0
        origin = np.array(self.origin)
        return self.camera(origin + eye, origin + aim, zoom)

    # ------------------------------------------------------------ drawing

    def draw(self, canvas: Any, t: float) -> None:
        camera = self._seen_from(t)
        b = Boxes()
        origin = np.array(self.origin, np.float64)
        since = t - ARRIVES_S
        lit = []
        for n, thing in enumerate(self.things):
            y, x, z = thing.high, thing.x, thing.z
            if (
                n == 0
                and self.action == "picks_up"
                and thing.kind in LOOSE
                and since > 0.35
                and self.people
            ):
                up = smooth((since - 0.35) / 0.5)
                hero = self._where(0, t)
                x, z = x + (hero.x - x) * up, z + (hero.z - z) * up
                y += (2.3 - y) * up
            elif thing.high:
                y += 0.06 * np.sin(t * 2.2 + n)
            if thing.built_in:
                continue
            opened = since - 0.45 if n == 0 and self.action == "opens" else -1.0
            clock = {"chest": 0.8, "door": 0.6, "letter": 0.8}.get(thing.kind)
            moment = t if clock is None else max(0.0, opened) + clock if opened > 0 else 0.0
            group = Boxes()
            THINGS[thing.kind](group, thing.value, moment)
            dark = n == 0 and not self._is_on(t)
            if dark:
                group.dim()
            spin = (
                t * 0.9
                if thing.kind in LOOSE
                and thing.kind not in ("letter", "phone", "clock", "coins", "bear")
                else 0.12 * np.sin(t * 0.8)
            )
            if thing.kind in ("wall", "gap", "flag", "light", "door", "shelf"):
                spin = 0.0
            b.add_group(group, origin + (x, y, z), spin, thing.size)
            if thing.kind in SHINING and not dark:
                lit.append((origin + (x, y + 0.6 * thing.size, z), thing.value))
        feet = []
        for n, who in enumerate(self.people):
            step = self._where(n, t)
            mouth = step.pose == "talk"
            b.add_group(
                person(who, step.pose, t + 0.7 * n, mouth=mouth),
                origin + (step.x, step.y, step.z),
                step.facing,
                1,
                step.pitch,
            )
            if step.y > -0.05:
                feet.append((step.x, step.z, 0.4 / (1 + step.y)))
        spots = [(x, z, s) for x, z, s in feet] + [
            (g.x, g.z, 0.55 * g.size)
            for n, g in enumerate(self.things)
            if g.kind != "gap"
            and not g.built_in
            and not (n == 0 and self.action == "picks_up" and since > 0.4)
        ]
        self._ground(canvas, camera, t, b, spots)
        for place, value in lit:
            shine_at(
                canvas,
                camera,
                place,
                1.5,
                mix(value, rgb("ffe9b0"), 0.4),
                0.3 + 0.08 * np.sin(t * 4),
            )
        if self.things and not self._is_on(t):
            canvas.drawColor(skia.Color(6, 8, 26, 95))
        self._words(canvas, camera, t)
        if self.action == "cheers":
            self._party(canvas, t)

    def _is_on(self, t: float) -> bool:
        """A lamp that goes out flickers first, and so does one that goes on."""
        switch = self.details.switch
        if not switch:
            return True
        flickers = 0.9 < t < 1.3 and int(t * 17) % 2 == 0
        return (t > 1.1 or flickers) if switch == "on" else (t < 1.1 or flickers)

    def _ground(
        self,
        canvas: Any,
        camera: Camera,
        t: float,
        b: Boxes,
        spots: list[tuple[float, float, float]],
    ) -> None:
        """The place, the shadows on it, and then the people and things."""
        nothing = Boxes()
        self.place.backdrop(canvas, camera, t, nothing)  # type: ignore[attr-defined]
        origin = np.array(self.origin)
        for x, z, size in spots:
            shadow(canvas, camera, origin + (x, 0.015, z), size, 0.32)
        light = Light((-0.45, 0.6, -0.8), 12, 48)
        look = self.look
        if isinstance(self.place, Room | Corridor | Street | Inside):
            # The lamps are above and in front.
            look = replace(look, ambient=mix(look.ambient, rgb("c9c4e0"), 0.35), sun=look.sun * 0.6)
        if not self._over_hole:
            draw(canvas, camera, b.frozen(), look, light)
            return
        # The front edge of the hole hides who is in it.
        solid = b.frozen()
        low = solid.corners[..., 1].min(1) < -0.02
        draw(canvas, camera, solid.where(~low), look, light)
        edge = [
            camera.at(origin + (x, 0.0, z))
            for x, z in ((-0.75, 1.1), (0.75, 1.1), (0.75, -1.1), (-0.75, -1.1))
        ]
        if all(edge):
            (ax, ay, _), (bx, by, _), (cx, cy, _), (dx, dy, _) = (e for e in edge if e)
            path = skia.Path()
            path.addPoly(
                [
                    skia.Point(*p)
                    for p in ((dx, dy), (cx, cy), (bx, by), (bx, 0), (ax, 0), (ax, ay))
                ],
                True,
            )
            canvas.save()
            canvas.clipPath(path, doAntiAlias=True)
            draw(canvas, camera, solid.where(low), look, light)
            canvas.restore()

    def _words(self, canvas: Any, camera: Camera, t: float) -> None:
        """What a sign says, in the plane of the sign."""
        for thing in self.things:
            if thing.kind != "sign":
                continue
            around = turn(0.12 * np.sin(t * 0.8))
            corners = []
            for x, y in ((-0.76, 1.8), (0.76, 1.8), (0.76, 1.1), (-0.76, 1.1)):
                place = (
                    np.array((x, y, -0.1)) * thing.size @ around.T
                    + self.origin
                    + (thing.x, thing.high, thing.z)
                )
                spot = camera.at(place)
                if spot is None:
                    return
                corners.append(skia.Point(spot[0], spot[1]))
            font = skia.Font(self.face, 100)
            text = thing.word.upper() or "!"
            lines = _on_lines(text)
            wide = [max(1.0, font.measureText(line)) for line in lines]
            across, down = 304.0, 140.0
            size = min(100.0, 100 * across * 0.92 / max(wide), down * 0.95 / len(lines))
            font.setSize(size)
            flat = [
                skia.Point(0, 0),
                skia.Point(across, 0),
                skia.Point(across, down),
                skia.Point(0, down),
            ]
            matrix = skia.Matrix()
            if not matrix.setPolyToPoly(flat, corners):
                return
            canvas.save()
            canvas.concat(matrix)
            paint = skia.Paint(AntiAlias=True, Color=skia.Color(48, 32, 28))
            for n, line in enumerate(lines):
                middle = down / 2 + (n - (len(lines) - 1) / 2) * size
                left = (across - wide[n] * size / 100) / 2
                canvas.drawString(line, left, middle + size * 0.36, font, paint)
            canvas.restore()

    def _party(self, canvas: Any, t: float) -> None:
        paint = skia.Paint(AntiAlias=True)
        for a, c, speed, size, luck in self.confetti:
            begin = t - 0.15 - 0.3 * luck
            if begin < 0:
                continue
            x = WIDTH * (0.5 + (a - 0.5) * (0.5 + 1.1 * min(1.0, begin)))
            y = HEIGHT * (
                0.42
                - (0.35 + 0.3 * c) * np.sin(min(1.0, begin * 1.4) * np.pi / 2)
                + 0.16 * max(0.0, begin - 0.5) * (0.6 + speed)
            )
            paint.setColor(colour(self.look.accents[int(luck * 97) % len(self.look.accents)]))
            canvas.save()
            canvas.translate(x, y)
            canvas.rotate(t * 200 * (speed - 0.5) + luck * 360)
            canvas.scale(1, float(np.cos(t * 7 + luck * 9)))
            canvas.drawRect(skia.Rect.MakeXYWH(-9 - 6 * size, -6, 18 + 12 * size, 12), paint)
            canvas.restore()


class _TowerFoot(Tower):
    #: So the door is free.
    first_step = 12


@dataclass
class _Standing:
    kind: str
    value: Rgb
    x: float
    z: float
    size: float
    high: float
    word: str
    #: Part of the place itself.
    built_in: bool


def _on_lines(text: str) -> list[str]:
    """A long name is easier to read on two lines."""
    words = text.split()
    if len(text) <= 9 or len(words) < 2:
        return [text]
    at = min(
        range(1, len(words)),
        key=lambda n: max(len(" ".join(words[:n])), len(" ".join(words[n:]))),
    )
    return [" ".join(words[:at]), " ".join(words[at:])]


def _facing(x: float, z: float) -> float:
    """The turn that makes a figure look that way. It looks to +z by itself."""
    return float(np.arctan2(x, z))
