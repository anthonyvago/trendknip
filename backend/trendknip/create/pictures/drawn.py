"""The source that always works: pictures that the app draws itself.

No key, no internet, no costs, and nothing of anybody else in the picture.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Literal

import trendknip

from ...pipeline import ffmpeg
from ...pipeline.colour import OUTPUT_ARGS
from ...pipeline.encoders import SOFTWARE
from ..model import DRAWN, Cost, Picture
from .base import Fetch, PictureError, SourceState, Wish
from .drawing.choice import NAMES, details_of, setting_of, shows_of, video_mood
from .drawing.details import FPS

#: Better than the export needs, because the picture is encoded again later.
QUALITY = 17
#: Processes that draw one scene together. They have a low priority, and one core stays free.
WORKERS = max(1, min(4, (os.cpu_count() or 2) - 1))
#: Starting a process takes as long as drawing some pictures.
LEAST_FRAMES = 40
POLL_S = 0.1


class Drawn:
    id = DRAWN
    kind: Literal["image", "video", "both"] = "video"

    def state(self) -> SourceState:
        return SourceState(ready=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """``ref`` is the name of a setting and the number of the variant.

        A story that stays in one place gives the same setting again. The next variant then
        looks different, and what people do there comes from the words.
        """
        shows = shows_of(wish)
        name = setting_of(shows)
        if details_of(wish, shows).amazed:
            name = f"stage:{shows.place}"  # with a face that can be seen
        taken = {picture.ref for picture in used if picture.source == self.id}
        variant = 0
        while f"{name}#{variant}" in taken:
            variant += 1
        return Picture(source=self.id, ref=f"{name}#{variant}", kind="video")

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        name, _, variant = picture.ref.partition("#")
        if name.partition(":")[0] not in NAMES:
            raise PictureError("picture_failed", "The app cannot draw this.")
        shows = shows_of(wish)
        frames = max(1, round(wish.duration_s * FPS) + 1)
        request: dict[str, object] = {
            "setting": name,
            "variant": variant,
            "details": asdict(details_of(wish, shows)),
            "mood": video_mood(wish),
            "look": wish.look.model_dump() if wish.look else None,
            "cast": [character.model_dump() for character in wish.cast],
            "duration_s": wish.duration_s,
            "seed": wish.seed,
            "scene": wish.scene,
            "ffmpeg": ffmpeg.ffmpeg_path(),
        }
        with tempfile.TemporaryDirectory(dir=to.folder, prefix=f"{to.name}-") as folder:
            file = _paint(request, frames, Path(folder), to)
            target = to.folder / f"{to.name}.mp4"
            file.replace(target)
        to.progress(1.0)
        return target


def _paint(request: dict[str, object], frames: int, folder: Path, to: Fetch) -> Path:
    """Several processes each draw a part of the scene."""
    count = min(WORKERS, max(1, frames // LEAST_FRAMES))
    edges = [frames * i // count for i in range(count + 1)]
    painters = []
    try:
        for i in range(count):
            part = {"first": edges[i], "last": edges[i + 1], "folder": str(folder)}
            painters.append(_Painter(request | part | {"output": _output(f"{i}.mp4")}))
        while any(painter.working for painter in painters):
            if to.cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            to.progress(min(1.0, sum(painter.done for painter in painters) / frames))
            time.sleep(POLL_S)
        for painter in painters:
            painter.check()
    finally:
        for painter in painters:
            painter.stop()
    if count == 1:
        return folder / "0.mp4"
    names = "".join(f"file '{i}.mp4'\n" for i in range(count))
    (folder / "parts.txt").write_text(names, encoding="utf-8")
    ffmpeg.run(
        ["-f", "concat", "-i", "parts.txt", "-c", "copy", "-movflags", "+faststart", "whole.mp4"],
        cwd=folder,
    )
    return folder / "whole.mp4"


def _output(name: str) -> list[str]:
    return [
        *("-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"),
        *(*SOFTWARE.args(QUALITY), "-threads", "2", *OUTPUT_ARGS),
        *("-an", "-video_track_timescale", "15360", name),
    ]


#: The installed app has this package in a folder that an isolated Python does not search.
_START = (
    "import sys; sys.path.insert(0, sys.argv[1]);"
    "from trendknip.create.pictures.drawing.painter import main; main()"
)


class _Painter:
    """One process that draws, see drawing/painter.py."""

    def __init__(self, request: dict[str, object]) -> None:
        self.done = 0
        self._errors: list[str] = []
        self._command = [sys.executable, "-I", "-B", "-X", "utf8"]
        self._command += ["-c", _START, str(Path(trendknip.__file__).parents[1])]
        self._process = subprocess.Popen(
            self._command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            # Windows: below the normal priority. Elsewhere the painter does it by itself.
            creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
            # The arrays are small, so more threads would only wait for each other.
            env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
        )
        assert self._process.stdin
        self._readers = [
            threading.Thread(target=work, daemon=True) for work in (self._count, self._listen)
        ]
        for reader in self._readers:
            reader.start()
        with contextlib.suppress(OSError), self._process.stdin as pipe:  # check() tells why
            json.dump(request, pipe)

    @property
    def working(self) -> bool:
        return self._process.poll() is None

    def _count(self) -> None:
        assert self._process.stdout
        for line in self._process.stdout:
            self.done = int(line)

    def _listen(self) -> None:
        assert self._process.stderr
        self._errors.extend(self._process.stderr)

    def check(self) -> None:
        if self._process.returncode != 0:
            log = "".join(self._errors)
            raise ffmpeg.FFmpegError("Drawing failed.", command=self._command, stderr=log)

    def stop(self) -> None:
        self._process.kill()
        self._process.wait()
        for reader in self._readers:
            reader.join()
        for pipe in (self._process.stdout, self._process.stderr):
            assert pipe
            pipe.close()
