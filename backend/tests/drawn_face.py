"""A drawing of a face that the real detector takes for one, so no photo is needed."""

from __future__ import annotations

import numpy as np

SKIN, DARK, WHITE, LIPS = (224, 172, 145), (55, 38, 32), (245, 245, 245), (180, 80, 80)


def draw_face(
    *,
    height: int = 540,
    width: int = 540,
    x: float = 270,
    y: float = 243,
    size: float = 120,
    mouth: float = 0.0,
) -> np.ndarray:
    """An RGB image with a face of ``size`` pixels wide around ``x``, ``y``.

    ``mouth`` is how far the mouth is open, as a fraction of the size.
    """
    ys, xs = np.mgrid[0:height, 0:width]
    image = np.ones((height, width, 3)) * (70, 95, 120)

    def oval(
        px: float, py: float, rx: float, ry: float, colour: tuple[int, int, int], soft: float = 0.12
    ) -> None:
        across, down = (xs - x - px * size) / (rx * size), (ys - y - py * size) / (ry * size)
        cover = np.clip((1 + soft - np.hypot(across, down)) / (2 * soft), 0, 1)[..., None]
        image[:] = image * (1 - cover) + np.array(colour) * cover

    oval(0, 2.0, 1.3, 1.0, (60, 60, 90))  # shoulders
    oval(0, 0.85, 0.3, 0.5, (190, 140, 115))  # neck
    oval(0, -0.12, 0.66, 0.8, DARK)  # hair
    oval(0, 0, 0.52, 0.7, SKIN)
    for side in (-1, 1):
        oval(side * 0.22, -0.1, 0.115, 0.055, WHITE)
        oval(side * 0.22, -0.1, 0.05, 0.05, DARK)
        oval(side * 0.22, -0.24, 0.14, 0.03, DARK)
    oval(0, 0.1, 0.05, 0.18, (205, 150, 125), 0.5)  # nose
    oval(0, 0.2, 0.09, 0.04, (180, 120, 100), 0.5)
    oval(0, 0.4, 0.19, 0.045 + mouth / 2, LIPS)
    if mouth:
        oval(0, 0.4, 0.15, mouth / 2, (60, 15, 20))
    return image.clip(0, 255).astype(np.uint8)
