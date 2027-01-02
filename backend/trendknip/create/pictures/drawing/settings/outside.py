"""A street at night, a forest, and two figures who talk."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import skia

from ..base import Setting
from ..figures import WHITE, birds, cloud, house, person, tree
from ..look import HEIGHT, WIDTH, colour, mix, rgb, sky, smooth
from ..world import Boxes, Camera, Light, draw, shadow, shine_at, turn


class Street(Setting):
    name = "street"
    description = (
        "a city street at night with lit windows and neon signs, seen while moving forward"
    )

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        self.speed = 2.6
        end = self.duration_s * self.speed + 75
        night = mix(look.sky_top, rgb("14162e"), 0.6)
        warm = (rgb("ffd58a"), rgb("ffe9bd"), rgb("9fdcff"))
        self.signs: list[tuple[Any, Any]] = []
        self.lamps: list[tuple[float, float]] = []
        for i in range(int(end / 2) + 5):
            z = -8 + i * 2.0
            for x in (-1.5, -0.5, 0.5, 1.5):
                b.add((x, -0.05, z), (1.0, 0.1, 2.0), night * 0.85 + 0.03, flat=True)
            if i % 2:
                b.add((0, 0.005, z), (0.12, 0.01, 1.1), rgb("ffe9a8"), shine=0.5)
            for side in (-1, 1):
                b.add((side * 2.6, 0.05, z), (1.2, 0.22, 2.0), night * 1.3 + 0.08 + 0.02 * (i % 2))
        for side in (-1, 1):
            z = -8.0
            while z < end:
                depth, width = 3.2 + rng.random() * 2.4, 3.0
                height = 6 + rng.random() * 13
                value = mix(
                    night,
                    look.accents[int(rng.integers(len(look.accents)))],
                    0.13 + 0.12 * rng.random(),
                )
                x = side * (3.2 + width / 2)
                b.add((x, height / 2, z + depth / 2), (width, height, depth), value * 1.5)
                face = side * 3.18
                shop = look.accents[int(rng.integers(len(look.accents)))]
                b.add(
                    (face, 1.0, z + depth / 2),
                    (0.1, 1.5, depth * 0.72),
                    mix(shop, rgb("ffcf87"), 0.6) * 0.85,
                    shine=0.8,
                )
                b.add((face - side * 0.25, 1.95, z + depth / 2), (0.6, 0.14, depth * 0.8), shop)
                rows, columns = int((height - 3) / 0.95), max(2, int(depth / 0.85))
                for row in range(rows):
                    for column in range(columns):
                        if rng.random() < 0.45:
                            zw = z + (column + 0.5) * depth / columns
                            b.add((face, 2.9 + row * 0.95, zw), (0.06, 0.5, 0.42),
                                  warm[int(rng.choice(3, p=(0.6, 0.25, 0.15)))], shine=0.55 + 0.45 * rng.random())  # fmt: skip
                if rng.random() < 0.55:
                    sign = look.accents[int(rng.integers(len(look.accents)))]
                    spot = (face - side * 0.5, 3.0 + rng.random() * 1.4, z + depth / 2)
                    b.add(spot, (0.8, 1.5, 0.16), sign * 0.3)
                    for n in range(3):
                        b.add(
                            (spot[0], spot[1] + 0.45 - n * 0.45, spot[2] - 0.1),
                            (0.5 - 0.12 * (n % 2), 0.2, 0.05),
                            sign,
                            shine=1,
                        )
                    self.signs.append((spot, sign))
                z += depth + 0.12
        for i in range(int(end / 7)):
            side = -1 if i % 2 else 1
            z = i * 7.0
            b.add((side * 2.15, 1.7, z), (0.09, 3.4, 0.09), night * 1.8 + 0.1)
            b.add((side * 1.8, 3.4, z), (0.8, 0.08, 0.12), night * 1.8 + 0.1)
            b.add((side * 1.5, 3.33, z), (0.34, 0.07, 0.2), rgb("fff0cf"), shine=1)
            self.lamps.append((side * 1.5, z))
        self.static = b.frozen()
        self.who = self.cast.next()
        self.cars = [
            (
                float(rng.random() * end),
                float(rng.choice((-1, 1))),
                look.accents[int(rng.integers(len(look.accents)))],
            )
            for _ in range(int(end / 14) + 1)
        ]
        # One comes by right at the start.
        self.walk = float(rng.choice((-1, 1)))
        self.cars[0] = (10.0, -1.0, self.cars[0][2])
        self.drops = rng.random((150, 4))

    def draw(self, canvas: Any, t: float) -> None:
        z = t * self.speed
        camera = self.camera(
            (0.5 * np.sin(t * 0.3), 2.0, z - 4.2),
            (0.3 * np.sin(t * 0.2), 2.15, z + 6),
            0.8,
            0.012 * np.sin(t * 0.5),
        )
        b = Boxes()
        b.add_group(person(self.who, "walk", t * 1.15), (2.35 * self.walk, 0.16, z + 2.2))
        self.backdrop(canvas, camera, t, b)

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        z = float(camera.position[2]) + 4.2
        dark = type(look)(**{**look.__dict__, "sun": look.sun * 0.25, "sky_top": mix(look.sky_top, rgb("0a0d22"), 0.5),
                             "ambient": mix(look.ambient, rgb("6068a0"), 0.4), "haze": mix(look.sky_low, look.sky_top, 0.45)})  # fmt: skip
        sky(canvas, dark, camera.horizon + 60)
        lights = []
        for place, side, value in self.cars:
            # On the right of the road, and away from the camera in the other lane.
            spot = place - t * 5 if side < 0 else place + t * 1.2
            x = side * 0.85
            if z - 2 < spot < z + 60:
                b.add((x, 0.42, spot), (1.05, 0.42, 2.1), value)
                b.add((x, 0.82, spot + 0.05 * side), (0.9, 0.4, 1.15), value * 0.5)
                front = -1.07
                shine = rgb("fff4d0") if side < 0 else rgb("ff3344")
                for s in (-1, 1):
                    b.add((x + s * 0.36, 0.45, spot + front), (0.22, 0.14, 0.06), shine, shine=1)
                    for w in (-0.65, 0.65):
                        b.add((x + s * 0.5, 0.2, spot + w), (0.14, 0.38, 0.38), rgb("15161f"))
                lights.append(((x, 0.45, spot + front), shine))
        draw(canvas, camera, self.static + b.frozen(), dark, Light((0.2, 0.9, -0.5), 8, 58))
        for spot, value in self.signs:
            if z - 3 < spot[2] < z + 40:
                shine_at(canvas, camera, spot, 2.2, value, 0.3)
                shine_at(canvas, camera, (spot[0] * 0.6, -spot[1], spot[2]), 2.6, value, 0.22)
        for x, place in self.lamps:
            if z - 3 < place < z + 45:
                shine_at(canvas, camera, (x, 3.2, place), 2.0, rgb("ffdf9e"), 0.35)
                # The wet road mirrors the lamps.
                shine_at(canvas, camera, (x, -3.2, place), 2.2, rgb("ffdf9e"), 0.22)
        for lamp, value in lights:
            shine_at(canvas, camera, lamp, 1.5, value, 0.5)
        if self.details.rain:
            rain(canvas, self.drops, t, mix(look.sky_low, WHITE, 0.5))


def rain(canvas: Any, drops: np.ndarray, t: float, value: Any, *, slant: float = 0.10) -> None:
    for near in (0, 1):
        path = skia.Path()
        for x, y, speed, size in drops[near::2]:
            fall = ((y + t * (1.3 + speed * 0.5 + near * 0.8)) % 1.2 - 0.1) * HEIGHT
            left = ((x - fall / HEIGHT * slant) % 1.1 - 0.05) * WIDTH
            length = 34 + size * 46 + near * 60
            path.moveTo(left, fall)
            path.lineTo(left - length * slant, fall + length)
        canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style,
                                         StrokeWidth=1.6 + 1.4 * near, Color=colour(value, 0.22 + 0.13 * near)))  # fmt: skip


def snow(canvas: Any, flakes: np.ndarray, t: float) -> None:
    paint = skia.Paint(AntiAlias=True)
    for x, y, speed, size in flakes:
        fall = ((y + t * (0.09 + speed * 0.09)) % 1.1 - 0.05) * HEIGHT
        left = ((x + 0.03 * np.sin(t * (0.6 + speed) + y * 20)) % 1.05 - 0.02) * WIDTH
        paint.setColor(skia.Color(255, 255, 255, int(120 + 110 * size)))
        canvas.drawCircle(left, fall, 2.5 + 6 * size, paint)


class Forest(Setting):
    name = "forest"
    description = (
        "a figure walks through a forest, with light between the trees or eyes in the dark"
    )

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        self.speed = 1.25
        end = self.duration_s * self.speed + 48
        self.bend = rng.random() * 6
        for i in range(-6, int(end)):
            for k in range(-9, 10):
                x, z = k * 1.0, i * 1.0
                road = abs(x - self.path(z)) < 0.95
                value = (
                    rgb("c8a26a") if road else mix(look.ground, look.ground2, float(rng.random()))
                )
                if self.details.snow and not road:
                    value = rgb("eef4fb")
                rise = 0 if road else 0.08 + 0.12 * rng.random() + 0.06 * max(0, abs(x) - 3)
                b.add((x, rise / 2 - 0.1, z), (1, rise + 0.2, 1), value, flat=road)
                if not road and rng.random() < 0.09:
                    h = 0.1 + rng.random() * 0.2
                    b.add(
                        (x + 0.2, rise + h / 2, z),
                        (0.12, h, 0.12),
                        look.accents[int(rng.integers(len(look.accents)))],
                    )
        self.eyes = []
        for _ in range(int(end * 2.5)):
            z = -4 + rng.random() * (end + 4)
            side = rng.choice((-1, 1))
            off = 2.5 + rng.random() ** 1.4 * 7
            x = self.path(z) + side * off
            big = 1.5 + rng.random() * 1.1
            b.add_group(
                tree(rng, look, "pine" if rng.random() < 0.6 else "round"), (x, 0.1, z), scale=big
            )
            if look.dark and rng.random() < 0.16:
                self.eyes.append(
                    (x - side * 0.6, 0.8 + rng.random() * 1.2, z - 0.8, rng.random() * 9)
                )
        self.static = b.frozen()
        self.who = self.cast.next()
        self.dust = rng.random((46, 4))
        self.flakes = rng.random((130, 4))

    def path(self, z: float) -> float:
        return 0.9 * float(np.sin(z * 0.16 + self.bend))

    def draw(self, canvas: Any, t: float) -> None:
        z = t * self.speed
        x = self.path(z)
        camera = self.camera((self.path(z - 3.8) + 0.3 * np.sin(t * 0.3), 2.15, z - 3.9),
                                (x * 0.6 + self.path(z + 5) * 0.4, 1.35, z + 3), 0.84)  # fmt: skip
        b = Boxes()
        b.add_group(
            person(self.who, "walk", t),
            (x, 0.02, z),
            float(np.arctan2(self.path(z + 0.5) - x, 0.5)),
        )
        self.backdrop(canvas, camera, t, b)

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        z = float(camera.position[2]) + 3.9
        x = self.path(z)
        sky(canvas, look, camera.horizon + 80)
        shine_at(canvas, camera, (6, 13, z + 60), 34, look.sun, 0.55)
        birds(b, (x - 1.2, 1.4, z + 5), t)
        for ex, ey, ez, luck in self.eyes:
            if (t * 0.5 + luck) % 3 > 0.25 and z + 1 < ez < z + 22:
                for s in (-1, 1):
                    b.add((ex + s * 0.12, ey, ez), (0.1, 0.1, 0.04), rgb("fff27a"), shine=1)
        draw(canvas, camera, self.static + b.frozen(), look, Light((0.5, 0.75, 0.35), 6, 34))
        self._beams(canvas, t)
        if self.details.snow:
            snow(canvas, self.flakes, t)
        if self.details.rain:
            rain(canvas, self.flakes, t, mix(look.sky_low, WHITE, 0.5))
        paint = skia.Paint(AntiAlias=True)
        for a, c, speed, size in self.dust:
            px = (a + 0.05 * np.sin(t * 0.5 + c * 9)) * WIDTH
            py = ((c - t * 0.02 * (0.5 + speed)) % 1) * HEIGHT
            alpha = 0.3 + 0.3 * np.sin(t * (1 + speed * 2) + a * 20)
            paint.setColor(colour(mix(look.sun, WHITE, 0.4), max(0.0, alpha)))
            canvas.drawCircle(px, py, 2 + 4 * size, paint)

    def _beams(self, canvas: Any, t: float) -> None:
        paint = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kPlus)
        for i in range(4):
            left = WIDTH * (0.25 + i * 0.26) + 24 * np.sin(t * 0.3 + i)
            wide = 60 + 44 * np.sin(i * 2.3 + t * 0.4)
            path = skia.Path()
            path.addPoly([skia.Point(left + 130, -20), skia.Point(left + 130 + wide, -20),
                          skia.Point(left - 330 + wide * 2.6, 1500), skia.Point(left - 430, 1500)], True)  # fmt: skip
            paint.setShader(skia.GradientShader.MakeLinear(
                [skia.Point(0, 0), skia.Point(0, 1500)], [colour(self.look.sun, 0.15), colour(self.look.sun, 0)]))  # fmt: skip
            canvas.drawPath(path, paint)


#: A longer view of people who talk gets another one.
SHOT_S = 2.4


class Meeting(Setting):
    name = "talk"
    description = "two or more figures stand together and talk, outside near a house"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        for i in range(-13, 14):
            for k in range(-4, 24):
                road = abs(k - 1) < 2
                value = (
                    mix(rgb("d9c7a3"), look.haze, 0.2)
                    if road
                    else mix(look.ground, look.ground2, float(rng.random()))
                )
                if self.details.snow and not road:
                    value = rgb("eef4fb")
                b.add(
                    (i, -0.1 + (0 if road else 0.05), k),
                    (1, 0.2, 1),
                    value * (0.97 + 0.06 * rng.random()),
                )
        taken = []
        for i, x in enumerate((-4.4, 0.4, 5.0)):
            b.add_group(
                house(rng, look, lit=look.dark),
                (x + rng.random(), 0.05, 7.5 + rng.random() * 3 + i % 2),
                0,
                1.55,
            )
            taken.append(x)
        for _ in range(16):
            x, z = rng.uniform(-12, 12), rng.uniform(4.4, 20)
            if z > 13 or abs(x) > 7:
                b.add_group(
                    tree(rng, look, str(rng.choice(("pine", "round")))),
                    (x, 0.05, z),
                    scale=1.3 + rng.random(),
                )
        for i in range(-10, 11):
            b.add((i * 0.8, 0.42, 4.0), (0.13, 0.75, 0.1), rgb("fbf4e6"))
        b.add((0, 0.5, 4.0), (16, 0.1, 0.06), rgb("fbf4e6"))
        for _ in range(4):
            b.add_group(
                cloud(rng),
                (rng.uniform(-14, 14), rng.uniform(8, 13), rng.uniform(20, 28)),
                scale=1.2,
            )
        self.static = b.frozen()
        self.people = [self.cast.next()]
        for _ in range(max(2, min(4, self.details.people)) - 1):
            self.people.append(self.cast.next())
        self.side = float(rng.choice((-1, 1)))
        self.shots = max(1, round(self.duration_s / SHOT_S))
        self.drops = rng.random((150, 4))

    def draw(self, canvas: Any, t: float) -> None:
        count = len(self.people)
        length = max(self.duration_s, 0.1) / self.shots
        shot = min(int(t / length), self.shots - 1)
        speaker = shot % count
        gap = 0.92 if count == 2 else 0.78
        places = [((i - (count - 1) / 2) * gap, 0.35 * (0 < i < count - 1)) for i in range(count)]
        camera = self._view_of(shot, t / length - shot, places[speaker])
        b = Boxes()
        for i, (who, (x, z)) in enumerate(zip(self.people, places, strict=True)):
            # Towards the one who speaks, and half towards the viewer.
            other = places[speaker][0] if i != speaker else places[(speaker + 1) % count][0]
            facing = np.pi - 0.62 * np.sign(other - x)
            pose = "talk" if i == speaker else ("sad" if self.details.sad else "stand")
            b.add_group(person(who, pose, t + i, mouth=i == speaker), (x, 0, z), facing)
        self.backdrop(canvas, camera, t, b, [(x, z) for x, z in places])

    def backdrop(
        self,
        canvas: Any,
        camera: Camera,
        t: float,
        b: Boxes,
        feet: Sequence[tuple[float, float]] = (),
    ) -> None:
        look = self.look
        sky(canvas, look, camera.horizon + 60)
        shine_at(canvas, camera, (self.side * 9, 17, 50), 32, look.sun, 0.5)
        sky_life = Boxes()
        birds(sky_life, (-2.5 * self.side, 2.6, 8), t)
        light = Light((-0.45, 0.6, -0.8), 9, 40)
        draw(canvas, camera, self.static + sky_life.frozen(), look, light)
        for x, z in feet:
            shadow(canvas, camera, (x, 0.01, z), 0.42)
        draw(canvas, camera, b.frozen(), look, light)
        if self.details.rain:
            rain(canvas, self.drops, t, mix(look.sky_low, WHITE, 0.5))
        if self.details.snow:
            snow(canvas, self.drops, t)

    def _view_of(self, shot: int, part: float, speaker: tuple[float, float]) -> Camera:
        """Everybody, and then close to the one who speaks. Always a little moving."""
        side = self.side * (1 if shot % 4 < 2 else -1)
        if shot % 2 == 0:
            wide = 2.75 if len(self.people) == 2 else 3.3
            return self.camera(
                (side * (0.7 - 0.5 * part), 1.45, -wide + 0.15 * part), (0, 1.12, 0), 0.92
            )
        x, z = speaker
        eye = (x * 0.4 + side * 0.25, 1.5, z - 1.95 + 0.12 * part)
        return self.camera(eye, (x * 0.9, 1.22, z), 0.92)


class Tower(Setting):
    name = "tower"
    description = "a figure climbs the steps around a high tower of blocks, with a door at the foot"

    STEP = 0.26
    RISE = 0.34
    REACH = 2.95

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        night = self.details.night or look.dark
        b = Boxes()
        first, second = (look.accents[i] for i in rng.permutation(len(look.accents))[:2])
        door = rgb(self.details.colour) if self.details.colour else look.accents[-1]
        for i in range(-11, 12):
            for k in range(-14, 16):
                value = mix(look.ground, look.ground2, float(rng.random()))
                b.add((i, -0.1, k), (1, 0.2, 1), value, flat=True)
        for floor in range(16):
            y = floor * 1.5
            value = mix(first if floor % 2 else second, WHITE, 0.12) * (0.8 if night else 1.0)
            b.add((0, y + 0.72, 0), (3.6, 1.44, 3.6), value)
            b.add((0, y + 1.47, 0), (3.85, 0.12, 3.85), value * 0.75, lift=0.3)
            for side in range(4):
                turned = turn(side * np.pi / 2)
                for x in (-1.05, 0, 1.05):
                    if floor == 0 and side == 0 and x == 0:
                        continue
                    lit = rng.random() < (0.22 if night else 0.0)
                    glass = rgb("ffd98a") if lit else mix(look.sky_top, rgb("20263c"), 0.55)
                    b.add((x, y + 0.8, -1.82), (0.55, 0.7, 0.06), glass, rotation=turned,
                          around=(0, y, 0), shine=0.9 if lit else 0.1, lift=0.6)  # fmt: skip
        b.add((0, 0.72, -1.84), (1.06, 1.46, 0.08), door * 0.6, lift=0.7)
        b.add((0, 0.7, -1.88), (0.88, 1.36, 0.08), door, shine=0.35, lift=0.8)
        b.add((0.3, 0.68, -1.95), (0.1, 0.1, 0.06), rgb("ffd23f"), shine=0.6, lift=0.9)
        for n in range(self.first_step, 80):
            value = look.accents[n % len(look.accents)]
            b.add(self.step(n), (0.95, 0.16, 0.95), value, rotation=turn(-n * self.STEP))
        for _ in range(26):
            x, z = rng.uniform(-11, 11), rng.uniform(-4, 15)
            if np.hypot(x, z) > 5.5:
                b.add_group(tree(rng, look, "pine"), (x, 0, z), scale=1 + rng.random())
        for _ in range(9):
            way, far = rng.uniform(0, 6.28), rng.uniform(9, 18)
            place = (np.cos(way) * far, rng.uniform(5, 16), 4 + abs(np.sin(way)) * far)
            b.add_group(cloud(rng), place)
        self.static = b.frozen()
        self.who = self.cast.next()
        self.first = int(rng.integers(0, 3))
        self.drops = rng.random((150, 4))

    #: The lowest steps would stand in front of the door.
    first_step = 0

    def step(self, n: float) -> tuple[float, float, float]:
        way = n * self.STEP - 2.0
        return (
            self.REACH * float(np.cos(way)),
            0.25 + n * self.RISE,
            self.REACH * float(np.sin(way)),
        )

    def draw(self, canvas: Any, t: float) -> None:
        # From one step to the next, with a little rest on each.
        climbed = self.first + t * 2.6
        whole = np.floor(climbed)
        hop = smooth((climbed - whole) * 1.5)
        x, y, z = self.step(whole + hop)
        air = 4 * hop * (1 - hop) * 0.45
        # The camera goes around with the figure, a little behind.
        seen = float(np.arctan2(z, x)) - 0.5
        eye = (np.cos(seen) * 6.4, y + 2.0, np.sin(seen) * 6.4)
        camera = self.camera(eye, (x * 0.6, y + 0.85, z * 0.6), 0.95)
        b = Boxes()
        ahead = self.step(whole + hop + 0.2)
        facing = float(np.arctan2(ahead[0] - x, ahead[2] - z))
        pose = "jump" if 0.05 < hop < 0.95 else "stand"
        b.add_group(person(self.who, pose, t), (x, y + 0.08 + air, z), facing)
        self.backdrop(canvas, camera, t, b)

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        sky(canvas, look, max(500.0, camera.horizon + 150))
        shine_at(canvas, camera, (14, 26, 60), 40, look.sun, 0.5)
        birds(b, (2.5, 1.5, 3.5), t)
        draw(canvas, camera, self.static + b.frozen(), look, Light((-0.5, 0.6, -0.6), 14, 44))
        if self.details.rain:
            rain(canvas, self.drops, t, mix(look.sky_low, WHITE, 0.5))
        if self.details.snow:
            snow(canvas, self.drops, t)
