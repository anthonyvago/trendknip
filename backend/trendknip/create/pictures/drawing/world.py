"""A small world of boxes with a camera, light, and haze. Drawn on the processor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import skia

from .look import HEIGHT, WIDTH, Look, Rgb, glow

#: x, y and z of the corners of a box around the origin.
_CORNERS = (
    np.array(
        [
            (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
        ],
        np.float64,
    )
    / 2
)  # fmt: skip
#: Corners per side. For the walls, the first two are the lower ones.
_FACES = np.array(
    [(0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)]
)
TOP = 4
NEAR = 0.15
#: How high the camera aims, as a part of the picture. Above the middle, because captions
#: and the buttons of the apps cover the lower part (pipeline/safe_area.py).
MIDDLE = 0.405


def turn(yaw: float = 0, pitch: float = 0, roll: float = 0) -> np.ndarray:
    """Rotation: first around z, then x, then y."""
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    cr, sr = np.cos(roll), np.sin(roll)
    return (
        np.array([(cy, 0, sy), (0, 1, 0), (-sy, 0, cy)])
        @ np.array([(1, 0, 0), (0, cp, -sp), (0, sp, cp)])
        @ np.array([(cr, -sr, 0), (sr, cr, 0), (0, 0, 1)])
    )


class Boxes:
    """Collects boxes. ``glow`` 1 means it shines by itself."""

    def __init__(self) -> None:
        self._corners: list[np.ndarray] = []
        self._colours: list[Any] = []
        self._glow: list[float] = []
        self._lift: list[float] = []
        self._flat: list[bool] = []

    def add(
        self,
        centre: Any,
        size: Any,
        value: Rgb,
        *,
        rotation: np.ndarray | None = None,
        around: Any = None,
        shine: float = 0,
        lift: float = 0,
        flat: bool = False,
    ) -> None:
        """``lift`` draws small parts, such as eyes, over what they are attached to.

        Of a ``flat`` box only the top is drawn, for a floor between other tiles.
        """
        corners = _CORNERS * np.asarray(size, np.float64) + np.asarray(centre, np.float64)
        if rotation is not None:
            pivot = np.asarray(centre if around is None else around, np.float64)
            corners = (corners - pivot) @ rotation.T + pivot
        self._corners.append(corners)
        self._colours.append(value)
        self._glow.append(shine)
        self._lift.append(lift)
        self._flat.append(flat)

    def dim(self) -> None:
        """Whatever shines goes out."""
        self._colours = [
            c * 0.3 if s > 0.3 else c for c, s in zip(self._colours, self._glow, strict=True)
        ]
        self._glow = [0.0] * len(self._glow)

    def add_group(
        self, group: Boxes, position: Any, yaw: float = 0, scale: float = 1, pitch: float = 0
    ) -> None:
        rotation = turn(yaw, pitch)
        place = np.asarray(position, np.float64)
        self._corners += [(c * scale) @ rotation.T + place for c in group._corners]
        self._colours += group._colours
        self._glow += group._glow
        self._lift += [lift * scale for lift in group._lift]
        self._flat += group._flat

    def frozen(self) -> Solid:
        if not self._corners:
            return Solid(np.zeros((0, 8, 3)), np.zeros((0, 3)), np.zeros(0), np.zeros(0),
                         np.zeros(0, bool))  # fmt: skip
        lists = (self._corners, self._colours, self._glow, self._lift, self._flat)
        return Solid(*(np.array(values) for values in lists))


@dataclass(frozen=True)
class Solid:
    corners: np.ndarray
    colours: np.ndarray
    shine: np.ndarray
    lift: np.ndarray
    flat: np.ndarray

    def moved(self, by: Any) -> Solid:
        corners = self.corners + np.asarray(by, np.float64)
        return Solid(corners, self.colours, self.shine, self.lift, self.flat)

    def where(self, chosen: np.ndarray) -> Solid:
        values = (self.corners, self.colours, self.shine, self.lift, self.flat)
        return Solid(*(value[chosen] for value in values))

    def __add__(self, other: Solid) -> Solid:
        return Solid(
            np.concatenate([self.corners, other.corners]),
            np.concatenate([self.colours, other.colours]),
            np.concatenate([self.shine, other.shine]),
            np.concatenate([self.lift, other.lift]),
            np.concatenate([self.flat, other.flat]),
        )


@dataclass
class Camera:
    position: Any
    yaw: float = 0
    #: Positive looks down.
    pitch: float = 0
    #: Larger brings everything closer.
    zoom: float = 1.0
    roll: float = 0

    def __post_init__(self) -> None:
        self.position = np.asarray(self.position, np.float64)
        self._to_view = turn(self.yaw, self.pitch, self.roll).T
        self._focal = HEIGHT * 0.62 * self.zoom

    @classmethod
    def towards(cls, position: Any, target: Any, zoom: float = 1.0, roll: float = 0) -> Camera:
        x, y, z = np.asarray(target, np.float64) - np.asarray(position, np.float64)
        return cls(position, float(np.arctan2(x, z)), float(-np.arctan2(y, np.hypot(x, z))),
                   zoom, roll)  # fmt: skip

    def view(self, points: np.ndarray) -> np.ndarray:
        return (points - self.position) @ self._to_view.T

    def screen(self, view: np.ndarray) -> np.ndarray:
        z = np.maximum(view[..., 2], 1e-6)
        return np.stack(
            [
                WIDTH / 2 + view[..., 0] / z * self._focal,
                HEIGHT * MIDDLE - view[..., 1] / z * self._focal,
            ],
            axis=-1,
        )

    def at(self, point: Any) -> tuple[float, float, float] | None:
        """Where a point is on the screen, and how large one step is there."""
        view = self.view(np.asarray(point, np.float64))
        if view[2] < NEAR:
            return None
        x, y = self.screen(view)
        return float(x), float(y), float(self._focal / view[2])

    @property
    def horizon(self) -> float:
        return float(HEIGHT * MIDDLE - np.tan(self.pitch) * self._focal)


@dataclass(frozen=True)
class Light:
    direction: Any = (-0.45, 0.8, -0.4)
    #: Where the haze begins, and where nothing is left to see.
    near: float = 12
    far: float = 60


def draw(canvas: Any, camera: Camera, solid: Solid, look: Look, light: Light) -> None:
    """Draw the boxes from far to near."""
    if not len(solid.corners):
        return
    view = camera.view(solid.corners)
    depth = view[..., 2]
    # Outside the picture, or lost in the haze.
    limit = np.maximum(depth, NEAR) / camera._focal
    seen = (
        (depth.max(1) > NEAR)
        & (depth.min(1) < light.far)
        & ((view[..., 0] / limit).min(1) < WIDTH / 2 + 20)
        & ((view[..., 0] / limit).max(1) > -WIDTH / 2 - 20)
        & ((view[..., 1] / limit).min(1) < HEIGHT * MIDDLE + 20)
        & ((view[..., 1] / limit).max(1) > -HEIGHT * (1 - MIDDLE) - 20)
    )
    seen |= (depth.min(1) < NEAR) & (depth.max(1) > NEAR)
    if not seen.any():
        return
    world, view = solid.corners[seen][:, _FACES], view[seen][:, _FACES]
    faces = len(_FACES)
    base = np.repeat(solid.colours[seen], faces, 0)
    shine = np.repeat(solid.shine[seen], faces)
    lift = np.repeat(solid.lift[seen], faces)
    world, view = world.reshape(-1, 4, 3), view.reshape(-1, 4, 3)

    normal = np.cross(world[:, 3] - world[:, 0], world[:, 1] - world[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    centre = world.mean(1)
    front = np.einsum("ij,ij->i", normal, camera.position - centre) > 1e-6
    front &= ~np.repeat(solid.flat[seen], faces) | (np.arange(len(front)) % faces == TOP)
    world, view, normal = world[front], view[front], normal[front]
    base, shine, lift = base[front], shine[front][:, None], lift[front]

    sun = np.asarray(light.direction, np.float64)
    sun = sun / np.linalg.norm(sun)
    direct = np.clip(normal @ sun, 0, 1)[:, None]
    upward = (normal[:, 1:2] + 1) / 2
    lit = base * (look.ambient * (0.45 + 0.5 * upward) + look.sun * direct * 0.85)
    lit = lit * (1 - shine) + base * 1.15 * shine
    distance = np.linalg.norm(view.mean(1), axis=1)
    haze = np.clip((distance - light.near) / (light.far - light.near), 0, 1)[:, None] ** 0.8
    haze = haze * (1 - 0.5 * shine)
    top = lit + (look.haze - lit) * haze
    wall = (np.abs(normal[:, 1:2]) < 0.5) & (shine < 0.5)
    low = np.where(wall, lit * 0.72, lit)
    low = low + (look.haze - low) * haze

    order = np.argsort(lift - distance)
    top_colour = _packed(top)
    low_colour = _packed(low)
    points = camera.screen(view)
    close = view[..., 2].min(1) < NEAR
    size = np.ptp(points, axis=1)
    # Nobody sees the shading of a small side, and it takes most of the time.
    flat = (np.abs(top - low).max(1) < 0.02) | (size.max(1) < SHADED_FROM)
    middle_colour = _packed((top + low) / 2)
    # A little larger hides the seams between sides that touch.
    points = _grown(points)
    plain, shaded = skia.Paint(AntiAlias=True), skia.Paint(AntiAlias=True)
    corners_of = points.tolist()
    for i in order.tolist():
        corners = corners_of[i]
        if close[i]:
            clipped = _clip(view[i])
            if len(clipped) < 3:
                continue
            corners = camera.screen(clipped).tolist()
        if flat[i] or close[i]:
            paint = plain
            paint.setColor(middle_colour[i])
        else:
            a, b, c, d = corners
            paint = shaded
            paint.setShader(
                skia.GradientShader.MakeLinear(
                    [
                        skia.Point((c[0] + d[0]) / 2, (c[1] + d[1]) / 2),
                        skia.Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                    ],
                    [top_colour[i], low_colour[i]],
                )
            )
        path = skia.Path()
        path.moveTo(*corners[0])
        for corner in corners[1:]:
            path.lineTo(*corner)
        path.close()
        canvas.drawPath(path, paint)


#: Pixels. Smaller sides get one colour.
SHADED_FROM = 45


def _grown(points: np.ndarray, by: float = 0.5) -> np.ndarray:
    """Every corner about half a pixel further from the middle."""
    outward = points - points.mean(1, keepdims=True)
    return points + outward * (by / np.maximum(np.abs(outward).max(2, keepdims=True), 1.0))


def _packed(colours: np.ndarray) -> list[int]:
    r, g, b = (np.clip(colours, 0, 1) * 255 + 0.5).astype(np.int64).T
    packed: list[int] = (0xFF000000 | r << 16 | g << 8 | b).tolist()
    return packed


def _clip(polygon: np.ndarray) -> np.ndarray:
    """What is left of a side that goes past the camera."""
    kept = []
    for a, b in zip(polygon, np.roll(polygon, -1, 0), strict=True):
        if a[2] >= NEAR:
            kept.append(a)
        if (a[2] >= NEAR) != (b[2] >= NEAR):
            kept.append(a + (b - a) * (NEAR - a[2]) / (b[2] - a[2]))
    return np.array(kept)


def shadow(canvas: Any, camera: Camera, point: Any, size: float, strength: float = 0.35) -> None:
    """A soft dark spot on the ground below something."""
    angles = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    flat = np.stack([np.cos(angles), np.zeros(16), np.sin(angles)], 1)
    view = camera.view(np.asarray(point, np.float64) + size * flat)
    if view[:, 2].min() < NEAR:
        return
    corners = camera.screen(view)
    path = skia.Path()
    path.addPoly([skia.Point(*p) for p in corners.tolist()], True)
    soft = skia.MaskFilter.MakeBlur(
        skia.kNormal_BlurStyle, max(1.0, float(np.ptp(corners[:, 1])) * 0.16)
    )
    paint = skia.Paint(
        AntiAlias=True, Color=skia.Color(10, 8, 30, int(255 * strength)), MaskFilter=soft
    )
    canvas.drawPath(path, paint)


def shine_at(canvas: Any, camera: Camera, point: Any, size: float, value: Rgb,
             strength: float = 0.6) -> None:  # fmt: skip
    place = camera.at(point)
    if place:
        x, y, scale = place
        glow(canvas, x, y, min(size * scale, 1600), value, strength)
