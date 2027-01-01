"""Turns pictures and a voice into a video of 1080 x 1920.

Every scene becomes a silent piece of exactly its number of pictures, all encoded the same
way. So pieces and whole videos can be put behind each other without encoding them again.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from pathlib import Path

from .. import files
from ..pipeline import colour, ffmpeg
from .model import Picture
from .speech import FPS

WIDTH, HEIGHT = 1080, 1920
#: Raise this when pieces would come out differently, so that they are made again.
VERSION = 1

#: Always the same encoder: pieces of two encoders cannot stand behind each other.
ENCODE = (
    *("-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-profile:v", "high"),
    *("-g", str(2 * FPS), "-bf", "2", "-video_track_timescale", "15360"),
)
#: The same mild, warm look for clips of different makers.
WARM = ",eq=contrast=1.03:saturation=1.06,colorbalance=rm=0.03:bm=-0.03,format=yuv420p"
#: How much a still picture grows or shrinks during a scene of five seconds.
ZOOM = 0.08
#: A still is made this much larger first. The window moves in whole pixels, which would
#: shake at its real size.
FINER = 3


def make_piece(
    picture: Picture,
    frames: int,
    folder: Path,
    *,
    number: int,
    title: Path | None = None,
    warm: bool = False,
    cancelled: Callable[[], bool] = lambda: False,
) -> Path:
    """The silent piece for one scene. An earlier one that is the same is used again.

    ``title`` is a picture as large as the video that goes over it. ``warm`` brings clips of
    different makers closer together.
    """
    source = Path(picture.file)
    state = source.stat()
    made_from = [
        *(VERSION, str(source), state.st_size, state.st_mtime_ns, picture.from_s, frames),
        number % 4,
    ]
    if title or warm:
        made_from += [str(title or ""), warm]
    name = hashlib.sha256(json.dumps(made_from).encode()).hexdigest()[:24]
    target = folder / f"piece-{name}.mp4"
    if target.is_file():
        return target
    info = ffmpeg.probe(source)
    if picture.kind == "image":
        given = ["-loop", "1", "-framerate", str(FPS), "-i", str(source)]
        filters = _still(frames, number)
    else:
        length = frames / FPS + 0.5
        given = ["-ss", f"{picture.from_s:.3f}", "-t", f"{length:.3f}", "-i", str(source)]
        # A video that is a little too short stays on its last picture.
        filters = f"{_fill(1)},fps={FPS}:start_time=0,tpad=stop=-1:stop_mode=clone"
    picture_of = f"[{ffmpeg.MAIN_PICTURE}]{filters},{colour.normalise(info)}{WARM if warm else ''}"
    graph = f"{picture_of},setsar=1[out]"
    if title:
        given += ["-loop", "1", "-framerate", str(FPS), "-i", str(title)]
        over = "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p"
        graph = (
            f"{picture_of},setsar=1[below];[1:v]{over},fade=t=in:st=0.15:d=0.35:alpha=1[over];"
            "[below][over]overlay=format=yuv420:shortest=0,format=yuv420p[out]"
        )
    with files.atomic_path(target) as temporary:
        ffmpeg.run(
            [
                *(*given, *ffmpeg.graph_args(graph, folder / f"graph-{name}.txt")),
                *("-map", "[out]", "-an", "-frames:v", str(frames), "-r", str(FPS)),
                *(*ENCODE, *colour.OUTPUT_ARGS, "-map_metadata", "-1", str(temporary)),
            ],
            cancelled=cancelled,
        )
    (folder / f"graph-{name}.txt").unlink(missing_ok=True)
    return target


def _fill(scale: int) -> str:
    size = f"{WIDTH * scale}:{HEIGHT * scale}"
    return f"scale={size}:force_original_aspect_ratio=increase:flags=lanczos,crop={size}"


def _still(frames: int, number: int) -> str:
    """In or out, and a little to one side: another movement for each next scene."""
    most = 1 + ZOOM * min(1.5, frames / FPS / 5)
    share = f"(on/{max(1, frames - 1)})"
    zoom = f"1+{most - 1:.4f}*{share}" if number % 2 == 0 else f"{most:.4f}-{most - 1:.4f}*{share}"
    side = 0.35 if number % 4 < 2 else 0.65
    return (
        f"{_fill(FINER)},zoompan=z='{zoom}':x='(iw-iw/zoom)*{side}':y='(ih-ih/zoom)*0.45'"
        f":d=1:s={WIDTH}x{HEIGHT}:fps={FPS}"
    )


def join(
    pieces: Sequence[Path],
    target: Path,
    *,
    sound: Path | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    on_progress: Callable[[float], None] | None = None,
    duration_s: float | None = None,
) -> Path:
    """Put pieces behind each other as they are, with a sound for all of them together."""
    listed = target.with_suffix(".txt")
    # The folder can have a quotation mark in it, from the name of the user.
    paths = [piece.resolve().as_posix().replace("'", r"'\''") for piece in pieces]
    lines = [f"file '{path}'" for path in paths]
    files.write_text(listed, "ffconcat version 1.0\n" + "\n".join(lines) + "\n")
    heard = ["-i", str(sound)] if sound else []
    audio = ["-map", "1:a", "-c:a", "aac", "-b:a", "192k"] if sound else ["-an"]
    try:
        with files.atomic_path(target) as temporary:
            ffmpeg.run(
                [
                    *("-f", "concat", "-safe", "0", "-i", str(listed), *heard),
                    *("-map", "0:v", "-c:v", "copy", *audio, "-map_metadata", "-1"),
                    *("-video_track_timescale", "15360", "-movflags", "+faststart"),
                    str(temporary),
                ],
                cancelled=cancelled,
                on_progress=on_progress,
                total_duration_s=duration_s,
            )
    finally:
        listed.unlink(missing_ok=True)
    return target
