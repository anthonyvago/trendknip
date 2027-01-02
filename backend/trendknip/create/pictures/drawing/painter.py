"""Draws one scene, in a process of its own.

Drawing keeps a processor core busy without letting other threads in, so the server
would stop answering. The process reads one request as JSON, writes how many
frames are done now and then, and ends. Its ffmpeg ends by itself when this process is gone.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import skia

from .base import Setting
from .details import FPS, Details, number_of
from .figures import Cast
from .look import HEIGHT, LOOKS, WIDTH, at_time, finish, from_palette, rgb
from .settings import SETTINGS


def make_setting(request: dict[str, Any]) -> Setting:
    """Everything follows from the request, so a scene can be made again."""
    # "stage:room" also says where, for who reads it.
    name = request["setting"].partition(":")[0]
    seed, mood, chosen = request["seed"], request["mood"], request.get("look")
    # The same people and colours in a whole video.
    looks = LOOKS[mood]
    look = looks[number_of("look", seed, mood) % len(looks)]
    view = (1.0, 1.0)
    if chosen:
        look = from_palette(chosen["palette"], chosen["light"])
        view = (HEIGHTS[chosen["camera"]["height"]], DISTANCES[chosen["camera"]["distance"]])
    if name != "stage":
        look = at_time(look, (request["details"].get("shows") or {}).get("time"))
    cast = Cast(
        np.random.default_rng(number_of("cast", seed)),
        request.get("cast", ()),
        request["details"].get("feeling", ""),
        [rgb(text) for text in chosen["palette"]["accents"]] if chosen else (),
    )
    rng = np.random.default_rng(number_of("scene", seed, request["scene"], request["variant"]))
    kind = SETTINGS[name]
    length = request["duration_s"] * pace_of(request)
    return kind(rng, look, length, Details(**request["details"]), cast, view)


HEIGHTS = {"low": 0.55, "normal": 1.0, "high": 1.6}
DISTANCES = {"near": 0.78, "normal": 1.0, "far": 1.35}


def pace_of(request: dict[str, Any]) -> float:
    chosen = request.get("look")
    return float(chosen["camera"]["pace"]) if chosen else 1.0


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
    if sys.platform != "win32":
        os.nice(5)  # the rest of the computer comes first
    request = json.load(sys.stdin)
    setting, pace = make_setting(request), pace_of(request)
    page = Page()
    size = f"{WIDTH}x{HEIGHT}"
    command = [
        *(request["ffmpeg"], "-hide_banner", "-loglevel", "error", "-y"),
        *("-f", "rawvideo", "-pix_fmt", "bgra", "-s", size, "-r", str(FPS), "-i", "pipe:0"),
        *request["output"],
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, cwd=Path(request["folder"])) as encoder:
        assert encoder.stdin
        for done, frame in enumerate(range(request["first"], request["last"]), 1):
            encoder.stdin.write(page.paint(setting, frame / FPS * pace).data)
            if done % 5 == 0:
                print(done, flush=True)
        encoder.stdin.close()
    sys.exit(encoder.returncode)


if __name__ == "__main__":
    main()
