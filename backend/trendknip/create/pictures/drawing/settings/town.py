"""A landscape of blocks with houses, seen from the air."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..base import Setting
from ..figures import birds, cloud, house, person, tree
from ..look import mix, rgb, sky, smooth
from ..world import Boxes, Light, draw, shine_at

SIZE = 46


class Town(Setting):
    name = "town"
    description = (
        "a village and landscape of blocks with trees, houses and water, seen from the air"
    )

    def prepare(self) -> None:
        rng, look = self.rng, self.look
        night = self.details.night or look.dark
        axis = np.arange(SIZE)
        x, z = np.meshgrid(axis, axis, indexing="ij")
        height = np.zeros((SIZE, SIZE))
        for scale, weight in ((0.11, 2.4), (0.23, 1.1), (0.5, 0.35)):
            a, b, c = rng.random(3) * 9
            height += (
                weight * np.sin(x * scale + a) * np.cos(z * scale + b + 0.4 * np.sin(x * 0.1 + c))
            )
        # Flat in the middle, for the houses.
        middle = np.hypot(x - SIZE / 2, z - SIZE / 2) / (SIZE / 2)
        height = np.round((height * np.clip(middle * 1.5 - 0.2, 0, 1) + 0.6 + middle * 1.6) * 2) / 2
        water = height < 0.1
        self.night = night
        static = Boxes()
        # A side can only be seen next to something lower.
        tops = np.where(water, -0.1, height)
        edge = np.pad(tops, 1, constant_values=-9)
        beside = (edge[:-2, 1:-1], edge[2:, 1:-1], edge[1:-1, :-2], edge[1:-1, 2:])
        hidden = np.minimum.reduce(beside) >= tops
        sand, snow, deep = rgb("ecd9a0"), rgb("f4f8ff"), mix(rgb("3aa6d8"), look.sky_top, 0.35)
        for i in range(SIZE):
            for k in range(SIZE):
                h = height[i, k]
                place = (i - SIZE / 2, k - SIZE / 2)
                if water[i, k]:
                    static.add(
                        (place[0], -0.35, place[1]),
                        (1, 0.5, 1),
                        deep * (1 + 0.05 * rng.random()),
                        flat=bool(hidden[i, k]),
                    )
                    continue
                if self.details.snow or h > 3.4:
                    top = snow
                elif h < 0.4:
                    top = sand
                else:
                    top = mix(look.ground, look.ground2, float(rng.random()) * 0.6 + 0.1 * h)
                static.add(
                    (place[0], h / 2 - 0.25, place[1]),
                    (1, h + 0.5, 1),
                    top,
                    flat=bool(hidden[i, k]),
                )
        taken: list[tuple[float, float]] = []

        def free(limit: float, reach: float) -> tuple[float, float, float] | None:
            for _ in range(20):
                i, k = rng.integers(3, SIZE - 3, 2)
                px, pz = i - SIZE / 2, k - SIZE / 2
                around = height[i - 1 : i + 2, k - 1 : k + 2]
                clear = all(np.hypot(px - a, pz - b) > reach for a, b in taken)
                if (
                    clear
                    and np.hypot(px, pz) < limit
                    and around.min() > 0.2
                    and np.ptp(around) < 0.6
                ):
                    taken.append((px, pz))
                    return float(px), float(height[i, k]), float(pz)
            return None

        self.lamps = []
        for _ in range(15):
            if spot := free(13, 3.4):
                static.add_group(
                    house(rng, look, lit=night), spot, float(rng.integers(4)) * np.pi / 2
                )
                self.lamps.append(spot)
        kinds = ("pine", "round") if rng.random() < 0.5 else ("round", "round", "pine")
        for _ in range(95):
            if spot := free(SIZE, 1.5):
                static.add_group(
                    tree(rng, look, str(rng.choice(kinds))), spot, scale=0.8 + rng.random() * 0.7
                )
        self.static = static.frozen()
        self.walkers = []
        for _ in range(4):
            if spot := free(9, 1.2):
                self.walkers.append((self.cast.next(), spot, rng.random() * 6))
        self.clouds = [(cloud(rng), rng.random(3), 0.7 + rng.random() * 0.6) for _ in range(5)]
        self.start = rng.random() * 6.28
        self.way = float(rng.choice((-1, 1)))

    def draw(self, canvas: Any, t: float) -> None:
        look = self.look
        angle = self.start + self.way * t * 0.085
        part = t / max(self.duration_s, 6)
        far = 21 - 5 * part
        eye = (np.cos(angle) * far, 12.5 - 2.5 * part, np.sin(angle) * far)
        camera = self.camera(eye, (0, 1.4, 0), 0.95)
        sky(canvas, look, max(200.0, camera.horizon + 260))
        moving = Boxes()
        for who, (x, y, z), phase in self.walkers:
            turned = t * 0.5 + phase
            spot = (x + np.cos(turned) * 0.9, y, z + np.sin(turned) * 0.9)
            moving.add_group(person(who, "walk", t + phase), spot, -turned, 0.62)
        birds(moving, (eye[0] * 0.55, 5.0, eye[2] * 0.55), t, 12)
        for shape, (a, b, c), scale in self.clouds:
            spot = ((a * 50 + t * 0.7) % 50 - 25, 7.4 + b * 2, c * 40 - 20)
            if np.linalg.norm(np.array(spot) - eye) > 9:
                moving.add_group(shape, spot, scale=scale)
        draw(canvas, camera, self.static + moving.frozen(), look, Light(near=20, far=52))
        if self.night:
            for n, (x, y, z) in enumerate(self.lamps):
                # One after the other in the first second.
                on = smooth((t - 0.07 * n) * 5)
                shine_at(canvas, camera, (x, y + 0.9, z), 2.6, rgb("ffb95e"), 0.45 * on)
