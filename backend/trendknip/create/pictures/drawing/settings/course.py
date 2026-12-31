"""A figure runs and jumps over blocks high in the air."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..base import Setting
from ..figures import cloud, outfit, person, tree
from ..look import mix, rgb, sky
from ..world import Boxes, Camera, Light, draw, shine_at, turn

SPEED = 6.2


class Course(Setting):
    name = "course"
    description = "a figure runs and jumps over colourful blocks high in the air, seen from behind"

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        self.who = outfit(self.cast)
        self.phase = rng.random() * 6
        self.bend = 1.6 + rng.random() * 1.6
        self.side = float(rng.choice((-1, 1)))
        static = Boxes()
        self.platforms: list[tuple[float, float]] = []
        self.coins: list[tuple[float, float, float]] = []
        self.bars: list[tuple[float, float]] = []
        z, n = -8.0, 0
        end = self.duration_s * SPEED + 70
        while z < end:
            length = 3.2 + rng.random() * 3.6
            gap = 1.5 + rng.random() * 0.8
            value = look.accents[(n + int(rng.random() < 0.25)) % len(look.accents)]
            step = 0.0
            while step < length:
                part = min(1.2, length - step)
                centre = z + step + part / 2
                x = self.path(centre)
                shade = value * (1.0 if int(centre / 1.2) % 2 else 0.93)
                static.add((x, -0.2, centre), (2.5, 0.4, part), shade)
                static.add((x, -0.55, centre), (2.2, 0.32, part), value * 0.7)
                step += part
            middle = z + length / 2
            kind = rng.random()
            if n > 1 and length > 4.4 and kind < 0.4:
                self.bars.append((middle, float(rng.choice((-1, 1)))))
            elif n > 1 and kind < 0.7:
                for side in (-1, 1):
                    static.add(
                        (self.path(middle) + side * 1.9, 1.8, middle),
                        (0.24, 3.6, 0.24),
                        rgb("fafafa"),
                    )
                static.add((self.path(middle), 3.7, middle), (4.2, 0.36, 0.36),
                           look.accents[(n + 2) % len(look.accents)], shine=0.55)  # fmt: skip
            for i in range(3):
                self.coins.append((z + 0.8 + i * 1.1, 0.75, float(i)))
            self.platforms.append((z, z + length))
            z += length + gap
            n += 1
        for _ in range(int(end / 5)):
            side = rng.choice((-1, 1))
            far = float(rng.random() * end)
            x = self.path(far) + side * (6 + rng.random() * 12)
            y = -5.5 + rng.random() * 5
            size = 1.4 + rng.random() * 2.2
            static.add(
                (x, y, far), (size * 1.5, 0.5, size * 1.5), mix(look.ground, rgb("ffffff"), 0.12)
            )
            static.add((x, y - 0.7, far), (size * 1.2, 1.0, size * 1.2), rgb("a47148") * 0.9)
            static.add((x, y - 1.6, far), (size * 0.7, 0.9, size * 0.7), rgb("85583a") * 0.9)
            static.add_group(tree(rng, look, str(rng.choice(("round", "pine")))), (x, y + 0.25, far),
                             scale=0.8 + rng.random() * 0.6)  # fmt: skip
        for _ in range(int(end / 3.2)):
            far = float(rng.random() * (end + 30))
            beside = float(rng.choice((-1, 1)))
            place = (self.path(far) + beside * (7 + rng.random() * 14), -9 + rng.random() * 17, far)
            static.add_group(cloud(rng), place, scale=0.9 + rng.random())
        self.static = static.frozen()

    def path(self, z: float) -> float:
        return self.bend * float(np.sin(z * 0.075 + self.phase)) + 0.9 * float(np.sin(z * 0.031))

    def height(self, z: float) -> float:
        """How high the figure is while it jumps from one block to the next."""
        for (_, end), (begin, _) in zip(self.platforms, self.platforms[1:], strict=False):
            a, b = end - 0.45, begin + 0.55
            if a < z < b:
                part = (z - a) / (b - a)
                return float(4 * part * (1 - part) * 1.15)
        for middle, _ in self.bars:
            part = (z - middle + 1.3) / 2.6
            if 0 < part < 1:
                return float(4 * part * (1 - part) * 1.2)
        return 0.0

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        z = t * SPEED
        x, y = self.path(z), self.height(z)
        back = 3.7 + 0.4 * np.sin(t * 0.35)
        eye = (
            self.path(z - back) + self.side * (0.9 + 0.8 * np.sin(t * 0.3)),
            2.65 + y * 0.35,
            z - back,
        )
        aim = (self.path(z + 5) * 0.7 + x * 0.3, 0.62 + y * 0.35, z + 5)
        camera = Camera.towards(eye, aim, 0.86, 0.03 * np.sin(t * 0.7))
        sky(canvas, look, max(300.0, camera.horizon + 200))
        shine_at(canvas, camera, (x + 20, 27, z + 90), 60, look.sun, 0.55)

        moving = Boxes()
        ahead = self.path(z + 0.5) - self.path(z - 0.5)
        moving.add_group(
            person(self.who, "jump" if y > 0.12 else "run", t),
            (x, y, z),
            float(np.arctan2(ahead, 1)),
        )
        for place, height, n in self.coins:
            if z - 0.1 < place < z + 45:
                spot = (
                    self.path(place),
                    height + self.height(place) + 0.08 * np.sin(t * 3 + n),
                    place,
                )
                around = turn(t * 3 + n)
                moving.add(spot, (0.42, 0.42, 0.1), rgb("ffc933"), rotation=around, shine=0.45)
                moving.add(spot, (0.24, 0.24, 0.14), rgb("fff0a8"), rotation=around, shine=0.45)
        for middle, way in self.bars:
            if z - 2 < middle < z + 50:
                # Sinks away behind the figure, before it is right in front of the camera.
                sink = min(0.0, middle - z + 0.7) * 0.9
                foot = (self.path(middle), 0.32 + sink, middle)
                moving.add(foot, (0.4, 0.64, 0.4), rgb("fafafa"))
                moving.add((foot[0], 0.4 + sink, middle), (2.6, 0.24, 0.24), rgb("ff3b4e"),
                           rotation=turn(way * t * 2.2), shine=0.6)  # fmt: skip
        draw(canvas, camera, self.static + moving.frozen(), look, Light(near=16, far=62))
