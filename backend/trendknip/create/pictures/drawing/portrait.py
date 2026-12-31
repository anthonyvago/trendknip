"""One figure on its own, for the editor of characters."""

from __future__ import annotations

import numpy as np
import skia

from ...look import Character
from .figures import Cast, person
from .look import LOOKS
from .world import Boxes, Camera, Light, draw, shadow

SIZE = (400, 600)
#: Drawn larger than shown, for smooth edges.
_SCALE = 2


def portrait(who: Character) -> bytes:
    """A PNG with a clear background. Takes some milliseconds."""
    width, height = (side * _SCALE for side in SIZE)
    surface = skia.Surface.MakeRasterN32Premul(width, height)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    camera = Camera.towards((0, 1.3, -4.1), (0, 0.9, 0), 1.0)
    # The camera makes upright pictures of 1080 wide: show the middle part of that.
    x, y, _ = camera.at((0, 0.9, 0)) or (0.0, 0.0, 1.0)
    canvas.translate(width / 2, height * 0.5)
    canvas.scale(1.5, 1.5)
    canvas.translate(-x, -y)
    light = Light((-0.4, 0.6, -1.0), 50, 90)
    shadow(canvas, camera, (0, 0, 0), 0.42, 0.25)
    figure = Boxes()
    dressed = Cast(np.random.default_rng(0), [who.model_dump()]).next()
    figure.add_group(person(dressed, "stand", 0.5), (0, 0, 0), np.pi - 0.45)
    draw(canvas, camera, figure.frozen(), LOOKS["happy"][0], light)
    picture = surface.makeImageSnapshot()
    small = picture.resize(
        *SIZE, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
    )
    return bytes(small.encodeToData(skia.kPNG, 100))
