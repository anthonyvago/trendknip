"""Rooms: a bedroom with a computer, and a long corridor."""

from __future__ import annotations

from typing import Any

import numpy as np
import skia

from ..base import Setting
from ..figures import WHITE, person
from ..look import HEIGHT, WIDTH, colour, mix, rgb, smooth
from ..world import Boxes, Camera, Light, draw, shine_at, turn


class Room(Setting):
    name = "room"
    description = (
        "a figure at a computer in a bedroom in the evening, the screen lights up the room"
    )

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b, floor_and_walls, rug = Boxes(), Boxes(), Boxes()
        accents = [look.accents[i] for i in rng.permutation(len(look.accents))]
        wall = mix(rgb("3b3f66"), look.sky_top, 0.45)
        floor = mix(rgb("8a5f45"), look.haze, 0.15)
        for i in range(9):
            floor_and_walls.add(
                (-3.6 + i * 0.9, -0.05, 0.4), (0.88, 0.1, 9), floor * (0.92 + 0.12 * (i % 2))
            )
        floor_and_walls.add((0, 2.4, 3.05), (8, 4.9, 0.1), wall)
        for side in (-1, 1):
            floor_and_walls.add((side * 3.3, 2.4, 0.6), (0.1, 4.9, 5.2), wall * 0.85)
        floor_and_walls.add((0, 0.14, 2.97), (8, 0.28, 0.08), wall * 1.35)
        rug.add((0, 0.01, 0.6), (3.4, 0.04, 2.6), accents[1] * 0.7)
        rug.add((0, 0.035, 0.6), (2.8, 0.03, 2.0), accents[1] * 0.9)
        # Window with the evening outside.
        self.window = (float(rng.choice((-1, 1))) * 0.95, 3.15)
        wx, wy = self.window
        b.add((wx, wy, 2.99), (1.7, 1.7, 0.08), WHITE * 0.95)
        b.add((wx, wy, 2.96), (1.5, 1.5, 0.08), mix(look.sky_top, look.sky_low, 0.35), shine=0.9)
        for _ in range(14):
            sx, sy = rng.random(2) * 1.35 - 0.67
            b.add((wx + sx, wy + abs(sy), 2.91), (0.03, 0.03, 0.02), WHITE, shine=1)
        for i in range(7):
            h = 0.2 + rng.random() * 0.55
            b.add(
                (wx - 0.64 + i * 0.213, wy - 0.75 + h / 2, 2.91),
                (0.2, h, 0.03),
                look.sky_top * 0.45,
            )
        b.add((wx, wy, 2.88), (0.07, 1.5, 0.05), WHITE * 0.95)
        b.add((wx, wy, 2.88), (1.5, 0.07, 0.05), WHITE * 0.95)
        # Desk with a screen.
        wood = rgb("caa27a")
        b.add((0, 0.86, 2.3), (3.0, 0.1, 1.0), wood)
        for side in (-1, 1):
            b.add((side * 1.38, 0.42, 2.3), (0.12, 0.84, 0.9), wood * 0.8)
        b.add((0, 1.55, 2.5), (1.75, 1.05, 0.08), rgb("20222f"))
        b.add((0, 0.98, 2.5), (0.16, 0.2, 0.14), rgb("20222f"))
        b.add((0, 0.93, 2.06), (0.9, 0.05, 0.3), rgb("2c2f42"))
        for i in range(9):
            b.add(
                (-0.38 + i * 0.095, 0.965, 2.06),
                (0.075, 0.03, 0.22),
                accents[i % len(accents)],
                shine=0.8,
            )
        b.add((-1.18, 1.15, 2.4), (0.3, 0.5, 0.4), rgb("272a3a"))
        b.add((1.12, 1.03, 2.35), (0.16, 0.24, 0.16), accents[2])
        b.add((1.12, 1.27, 2.35), (0.3, 0.26, 0.3), look.ground * 0.9)
        # Shelves, posters and a bed: never in the same place.
        shelf = -wx * 1.25
        for n in range(2):
            y = 2.75 + n * 0.85
            b.add((shelf, y, 2.85), (1.5, 0.07, 0.36), wood)
            x = -0.7
            while x < 0.6:
                w = 0.09 + rng.random() * 0.16
                h = 0.26 + rng.random() * 0.34
                b.add(
                    (shelf + x, y + 0.04 + h / 2, 2.85),
                    (w, h, 0.26),
                    accents[int(rng.integers(len(accents)))] * 0.9,
                )
                x += w + 0.02 + (0.3 if rng.random() < 0.15 else 0)
        self.bulbs = accents[:3]
        b.add((shelf * 1.9, 0.4, 0.4), (1.3, 0.5, 2.7), accents[0] * 0.75)
        b.add((shelf * 1.9, 0.72, 0.1), (1.34, 0.2, 2.0), accents[0])
        b.add((shelf * 1.9, 0.75, 1.4), (1.0, 0.24, 0.5), WHITE)
        # Chair.
        b.add((0, 0.5, 1.05), (0.72, 0.12, 0.66), rgb("2a2d40"))
        b.add((0, 0.24, 1.05), (0.1, 0.42, 0.1), rgb("555a75"))
        b.add((0, 0.06, 1.05), (0.7, 0.07, 0.7), rgb("2a2d40"))
        self.behind = (floor_and_walls.frozen(), rug.frozen())
        self.static = b.frozen()
        self.back = accents[3 % len(accents)] * 0.8
        self.who = self.cast.next()
        self.side = float(rng.choice((-1, 1)))
        self.game = [look.accents[int(i)] for i in rng.integers(0, len(look.accents), 40)]
        self.bumps = rng.random(40)

    def draw(self, canvas: Any, t: float) -> None:
        part = t / max(self.duration_s, 5)
        eye = (self.side * (1.5 - 1.0 * part), 2.3 - 0.2 * part, -2.3 + 0.8 * part)
        camera = Camera.towards(eye, (0, 1.75, 2.2), 0.84)
        b = Boxes()
        b.add_group(person(self.who, "sit", t), (0, 0.42, 1.08), 0)
        self.backdrop(canvas, camera, t, b)

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        canvas.clear(colour(look.sky_top * 0.3))
        for i in range(12):
            # The little lamps go on one after the other.
            on = smooth((t - 0.15 - 0.06 * i) * 6) * (0.8 + 0.2 * np.sin(t * 2 + i * 2.1))
            place = (-3.0 + i * 0.545, 4.25 - 0.18 * np.sin(np.pi * ((i * 0.5) % 1)), 2.9)
            b.add(place, (0.09, 0.12, 0.09), self.bulbs[i % 3] * (0.25 + 0.75 * on), shine=1)
        # The screen shows a little game of blocks. It goes on first.
        glass = mix(look.sky_low, WHITE, 0.25) * (0.15 + 0.85 * smooth(t * 5))
        b.add((0, 1.55, 2.45), (1.62, 0.92, 0.03), glass, shine=1)
        shift = t * 1.6
        for i in range(12):
            n = int(i + shift)
            h = 0.12 + self.bumps[n % 40] * 0.34
            x = -0.8 + (i - shift % 1) * 0.142
            if abs(x) < 0.73:
                b.add((x, 1.1 + h / 2, 2.42), (0.135, h, 0.03), self.game[n % 40], shine=1)
        hop = abs(np.sin(t * 5)) * 0.15
        b.add((-0.25, 1.55 + hop, 2.40), (0.1, 0.14, 0.03), WHITE, shine=1)
        dim = 0.95 + 0.05 * np.sin(t * 7) * np.sin(t * 2.3)
        dark = type(look)(**{**look.__dict__, "ambient": look.ambient * dim, "sun": look.sun * 0.4})
        # Behind the figure, so it comes last and never cuts through the desk.
        chair = Boxes()
        chair.add((0, 1.0, 0.72), (0.74, 0.86, 0.12), self.back)
        light = Light((0.1, 0.6, -0.6), 20, 80)
        for solid in (*self.behind, self.static + b.frozen() + chair.frozen()):
            draw(canvas, camera, solid, dark, light)
        shine_at(
            canvas,
            camera,
            (0, 1.6, 2.3),
            3.3,
            mix(look.sky_low, rgb("8fc7ff"), 0.4),
            0.42 + 0.05 * np.sin(t * 6),
        )
        wx, wy = self.window
        shine_at(canvas, camera, (wx, wy, 2.8), 1.7, look.sky_low, 0.2)


class Corridor(Setting):
    name = "corridor"
    description = "a long dark corridor with doors and lamps that flicker, the camera walks forward"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        b = Boxes()
        length = int(self.duration_s * 1.3 / 3 + 12) * 3
        wall = mix(rgb("4a4a63"), look.haze, 0.35)
        door = look.accents[int(rng.integers(len(look.accents)))] * 0.75
        self.lamps: list[tuple[float, float]] = []
        opened = int(rng.integers(3, 6))
        for n in range(-1, length // 3):
            z = n * 3.0
            for i in range(4):
                value = mix(look.ground2, rgb("d8d0c4"), 0.35) * (0.75 if (i + n) % 2 else 0.95)
                b.add((-1.2 + i * 0.8, -0.05, z), (0.8, 0.1, 1.5), value)
                b.add(
                    (-1.2 + i * 0.8, -0.05, z + 1.5),
                    (0.8, 0.1, 1.5),
                    value * (1.25 if (i + n) % 2 else 0.8),
                )
            b.add((0, 3.45, z + 0.75), (3.3, 0.1, 3), wall * 0.6)
            for side in (-1, 1):
                b.add((side * 1.65, 1.7, z + 0.75), (0.1, 3.4, 3), wall)
                b.add((side * 1.59, 0.5, z + 0.75), (0.05, 1.0, 3), wall * 0.72)
                b.add((side * 1.58, 1.03, z + 0.75), (0.08, 0.07, 3), wall * 1.35)
                b.add((side * 1.585, 1.12, z), (0.08, 2.24, 1.14), wall * 1.5)
                if n > 1 and (n * 2 + (side > 0)) % opened == 0:
                    b.add((side * 1.57, 1.08, z), (0.1, 2.16, 0.98), look.sky_low, shine=0.8)
                    b.add(
                        (side * 1.2, 1.08, z + 0.42),
                        (0.9, 2.14, 0.07),
                        door,
                        rotation=turn(side * 0.35),
                    )
                else:
                    b.add(
                        (side * 1.56, 1.08, z), (0.1, 2.16, 0.98), door * (0.8 + 0.3 * rng.random())
                    )
                    b.add((side * 1.5, 1.05, z - 0.36), (0.07, 0.08, 0.08), rgb("f2cf63"))
                    b.add((side * 1.5, 1.75, z), (0.05, 0.2, 0.3), rgb("f4ecd8"))
            b.add((0, 3.37, z + 1.5), (0.95, 0.08, 0.3), rgb("ffeecb"), shine=1)
            self.lamps.append((z + 1.5, float(rng.random())))
        self.static = b.frozen()
        self.who = self.cast.next()
        self.speed = 1.05

    def draw(self, canvas: Any, t: float) -> None:
        z = t * self.speed
        step = t * 3.4
        eye = (0.1 * np.sin(step / 2), 1.72 + 0.035 * abs(np.sin(step)), z - 3.2)
        camera = Camera.towards(
            eye, (0.25 * np.sin(t * 0.4), 1.42, z + 4), 0.8, 0.012 * np.sin(step / 2)
        )
        b = Boxes()
        b.add_group(person(self.who, "walk", t), (0, 0, z), 0.1 * np.sin(t * 0.7))
        self.backdrop(canvas, camera, t, b)

    def backdrop(self, canvas: Any, camera: Camera, t: float, b: Boxes) -> None:
        look = self.look
        z = float(camera.position[2]) + 3.2
        canvas.clear(colour(look.haze * 0.35))
        start = 1.0 if t > 0.75 or 0.2 < t < 0.35 or 0.5 < t < 0.6 else 0.3
        flicker = start if np.sin(t * 2.1) + np.sin(t * 13.7) * 0.6 > -0.95 else 0.35
        dark = type(look)(**{**look.__dict__, "ambient": look.ambient * 1.7 * flicker,
                             "sun": look.sun * 0.35 * flicker, "haze": look.haze * 0.3})  # fmt: skip
        draw(canvas, camera, self.static + b.frozen(), dark, Light((0.15, 0.9, -0.35), 4, 27))
        for place, luck in self.lamps:
            if z - 2.5 < place < z + 24:
                on = (
                    1.0
                    if luck > 0.25
                    else float(np.sin(t * (9 + luck * 20)) + np.sin(t * 3.1 + luck * 9) > 0)
                )
                shine_at(canvas, camera, (0, 3.2, place), 2.3, rgb("ffdca8"), 0.2 * on * flicker)
        self._beam(canvas, flicker)

    def _beam(self, canvas: Any, flicker: float) -> None:
        """Dark edges, as if the light only reaches so far."""
        edge = self.look.haze * 0.08
        shader = skia.GradientShader.MakeRadial(
            skia.Point(WIDTH / 2, HEIGHT * 0.5),
            HEIGHT * 0.6,
            [colour(edge, 0), colour(edge, 0.05), colour(edge, 0.55)],
            [0, 0.5, 1],
        )
        canvas.drawPaint(skia.Paint(Shader=shader, Dither=True))
