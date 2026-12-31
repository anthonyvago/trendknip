"""The source that always works: pictures that the app draws itself.

No key, no internet, no costs, and nothing of anybody else in the picture.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from ...pipeline import ffmpeg
from ...pipeline.colour import OUTPUT_ARGS
from ...pipeline.encoders import SOFTWARE
from ..model import DRAWN, Cost, Picture
from .base import Fetch, PictureError, SourceState, Wish
from .drawing.choice import NAMES, details_of, mood_of, ranked
from .drawing.details import FPS

#: Better than the export needs, because the picture is encoded again later.
QUALITY = 17
#: How many pictures before this one should look different.
APART = 4


class Drawn:
    id = DRAWN
    kind: Literal["image", "video", "both"] = "video"

    def state(self) -> SourceState:
        return SourceState(ready=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """``ref`` is the name of a setting and the number of the variant."""
        drawn = [picture.ref for picture in used if picture.source == self.id]
        recent = {ref.partition("#")[0] for ref in drawn[-APART:]}
        names = ranked(wish)
        # What fits second best is better than the same picture once more.
        name = next((n for n in names if n not in recent), names[0])
        variant = sum(ref.partition("#")[0] == name for ref in drawn)
        while f"{name}#{variant}" in drawn:
            variant += 1
        return Picture(source=self.id, ref=f"{name}#{variant}", kind="video")

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        name, _, variant = picture.ref.partition("#")
        if name not in NAMES:
            raise PictureError("picture_failed", "The app cannot draw this.")
        target = to.folder / f"{to.name}.mp4"
        partial = to.folder / f"{to.name}.part.mp4"
        frames = max(1, round(wish.duration_s * FPS) + 1)
        request = {
            "setting": name,
            "variant": variant,
            "details": asdict(details_of(wish)),
            "mood": mood_of(wish),
            "duration_s": wish.duration_s,
            "seed": wish.seed,
            "scene": wish.scene,
            "frames": frames,
            "ffmpeg": ffmpeg.ffmpeg_path(),
            "folder": str(to.folder),
            "output": [
                *("-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"),
                *SOFTWARE.args(QUALITY),
                *OUTPUT_ARGS,
                *("-an", "-movflags", "+faststart", partial.name),
            ],
        }
        try:
            _paint(request, frames, to)
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
        to.progress(1.0)
        return target


def _paint(request: dict[str, object], frames: int, to: Fetch) -> None:
    command = [sys.executable, "-I", "-B", "-X", "utf8"]
    command += ["-m", "trendknip.create.pictures.drawing.painter"]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdin and process.stdout and process.stderr
    errors: list[str] = []
    listener = threading.Thread(target=errors.extend, args=(process.stderr,), daemon=True)
    listener.start()
    try:
        with process.stdin:
            json.dump(request, process.stdin)
        for line in process.stdout:
            if to.cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            to.progress(min(1.0, int(line) / frames))
        if process.wait() != 0:
            raise ffmpeg.FFmpegError("Drawing failed.", command=command, stderr="".join(errors))
    finally:
        process.kill()
        process.wait()
        listener.join()
        process.stdout.close()
        process.stderr.close()
