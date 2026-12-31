"""Draws one scene, in a process of its own.

Drawing keeps a processor core busy without letting other threads in, so the server
would stop answering. The process reads one request as JSON, writes the number of the
last frame now and then, and ends. Its ffmpeg ends by itself when this process is gone.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import skia

from .base import Setting
from .details import FPS, Details, number_of
from .look import HEIGHT, LOOKS, WIDTH, finish
from .settings import SETTINGS


def make_setting(request: dict[str, Any]) -> Setting:
    """Everything follows from the request, so a scene can be made again."""
    seed, mood = request["seed"], request["mood"]
    looks = LOOKS[mood]
    # The same people and colours in a whole video.
    look = looks[number_of("look", seed, mood) % len(looks)]
    cast = np.random.default_rng(number_of("cast", seed))
    rng = np.random.default_rng(number_of("scene", seed, request["scene"], request["variant"]))
    kind = SETTINGS[request["setting"]]
    return kind(rng, look, request["duration_s"], Details(**request["details"]), cast)


class Page:
    """One picture in memory that is drawn over and over."""

    def __init__(self) -> None:
        self.pixels = np.zeros((HEIGHT, WIDTH, 4), np.uint8)
        self._surface = skia.Surface(self.pixels, colorType=skia.kBGRA_8888_ColorType)

    def paint(self, setting: Setting, t: float) -> np.ndarray:
        canvas = self._surface.getCanvas()
        canvas.clear(skia.ColorBLACK)
        setting.draw(canvas, t)
        finish(canvas, setting.look)
        return self.pixels


def main() -> None:
    request = json.load(sys.stdin)
    setting = make_setting(request)
    page = Page()
    size = f"{WIDTH}x{HEIGHT}"
    command = [
        *(request["ffmpeg"], "-hide_banner", "-loglevel", "error", "-y"),
        *("-f", "rawvideo", "-pix_fmt", "bgra", "-s", size, "-r", str(FPS), "-i", "pipe:0"),
        *request["output"],
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, cwd=Path(request["folder"])) as encoder:
        assert encoder.stdin
        for frame in range(request["frames"]):
            encoder.stdin.write(page.paint(setting, frame / FPS).data)
            if frame % 10 == 9:
                print(frame + 1, flush=True)
        encoder.stdin.close()
    sys.exit(encoder.returncode)


if __name__ == "__main__":
    main()
