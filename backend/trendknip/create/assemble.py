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


def piece_file(
    picture: Picture,
    frames: int,
    folder: Path,
    *,
    number: int,
    title: Path | None = None,
    warm: bool = False,
) -> Path:
    """Where the piece is when it was made. Raises ``OSError`` without the picture itself."""
    source = Path(picture.file)
    state = source.stat()
    made_from = [
        *(VERSION, str(source), state.st_size, state.st_mtime_ns, picture.from_s, frames),
        number % 4,
    ]
    if title or warm:
        made_from += [str(title or ""), warm]
    name = hashlib.sha256(json.dumps(made_from).encode()).hexdigest()[:24]
    return folder / f"piece-{name}.mp4"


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
    target = piece_file(picture, frames, folder, number=number, title=title, warm=warm)
    if not target.is_file():
        _encode(picture, frames, target, number, title, warm, cancelled)
    return target


def _encode(
    picture: Picture,
    frames: int,
    target: Path,
    number: int,
    title: Path | None,
    warm: bool,
    cancelled: Callable[[], bool],
    *,
    after: int = 0,
) -> None:
    """``after``: this is the part that follows so many pictures of the same scene."""
    source = Path(picture.file)
    folder, name = target.parent, target.stem
    info = ffmpeg.probe(source)
    if picture.kind == "image":
        given = ["-loop", "1", "-framerate", str(FPS), "-i", str(source)]
        filters = _still(frames, number, after)
    else:
        length = frames / FPS + 0.5
        start_s = picture.from_s + after / FPS
        given = ["-ss", f"{start_s:.3f}", "-t", f"{length:.3f}", "-i", str(source)]
        # A video that is a little too short stays on its last picture.
        filters = f"{_fill(1)},fps={FPS}:start_time=0,tpad=stop=-1:stop_mode=clone"
    picture_of = f"[{ffmpeg.MAIN_PICTURE}]{filters},{colour.normalise(info)}{WARM if warm else ''}"
    graph = f"{picture_of},setsar=1[out]"
    if title:
        given += ["-loop", "1", "-framerate", str(FPS), "-i", str(title)]
        over = "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p"
        appears = "" if after else ",fade=t=in:st=0.15:d=0.35:alpha=1"
        graph = (
            f"{picture_of},setsar=1[below];[1:v]{over}{appears}[over];"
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


def fitted(
    piece: Path,
    made: int,
    frames: int,
    picture: Picture,
    *,
    number: int,
    title: Path | None = None,
    warm: bool = False,
    last: bool = False,
    cancelled: Callable[[], bool] = lambda: False,
) -> tuple[list[Path], int]:
    """The piece of ``made`` pictures for a scene that now lasts ``frames``, without making it
    again. Another voice only changes the lengths, so this is what makes that quick.

    Returns files for behind each other, named ``fit-``, and how many pictures they have. That
    can be one or two fewer, because a video can only be cut at some places. The next scene then
    starts that much earlier, and the last one is filled up.
    """
    folder = piece.parent
    if made < frames:
        extra = folder / f"fit-{number}-more.mp4"
        _add_to(piece, made, frames - made, picture, extra, number, title, warm, cancelled)
        return [piece, extra], frames
    if made == frames:
        return [piece], frames
    size = _place_to_cut(piece, frames)
    cut = folder / f"fit-{number}.mp4"
    with files.atomic_path(cut) as temporary:
        ffmpeg.run(
            [
                *("-i", str(piece), "-map", "0:v", "-c", "copy", "-frames:v", str(size)),
                *("-video_track_timescale", "15360", "-map_metadata", "-1", str(temporary)),
            ],
            cancelled=cancelled,
        )
    if size == frames or not last:
        return [cut], size
    rest = folder / f"fit-{number}-rest.mp4"
    _copy_of(piece, size, frames - size, rest, cancelled)
    return [cut, rest], frames


def _place_to_cut(piece: Path, most: int) -> int:
    """The largest number of pictures whose data is complete by itself. In a video some pictures
    are stored behind one that is shown after them."""
    shown = ffmpeg.packet_times(piece)
    order = {time: index for index, time in enumerate(sorted(shown))}
    highest, best = -1, 1
    for count, time in enumerate(shown[:most], 1):
        highest = max(highest, order[time])
        if highest == count - 1:
            best = count
    return best


def _add_to(
    piece: Path,
    made: int,
    frames: int,
    picture: Picture,
    target: Path,
    number: int,
    title: Path | None,
    warm: bool,
    cancelled: Callable[[], bool],
) -> None:
    """More of the same clip when it is long enough, and otherwise its last picture."""
    source = Path(picture.file)
    target.unlink(missing_ok=True)
    try:
        there = picture.kind == "image" or (
            ffmpeg.probe(source).duration_s - picture.from_s - made / FPS > 0.2
        )
    except (OSError, ffmpeg.FFmpegError):
        there = False  # the user moved the file, and the video stays as it was
    if there:
        _encode(picture, frames, target, number, title, warm, cancelled, after=made)
    else:
        _copy_of(piece, made - 1, frames, target, cancelled)


def _copy_of(
    piece: Path, first: int, frames: int, target: Path, cancelled: Callable[[], bool]
) -> None:
    """Pictures of a piece from ``first`` on. The last one stays when there are too few."""
    filters = f"trim=start_frame={first},setpts=PTS-STARTPTS,tpad=stop=-1:stop_mode=clone"
    with files.atomic_path(target) as temporary:
        ffmpeg.run(
            [
                *("-i", str(piece), "-vf", filters, "-an", "-frames:v", str(frames)),
                *("-r", str(FPS), *ENCODE, *colour.OUTPUT_ARGS, "-map_metadata", "-1"),
                str(temporary),
            ],
            cancelled=cancelled,
        )


def _fill(scale: int) -> str:
    size = f"{WIDTH * scale}:{HEIGHT * scale}"
    return f"scale={size}:force_original_aspect_ratio=increase:flags=lanczos,crop={size}"


def _still(frames: int, number: int, after: int = 0) -> str:
    """In or out, and a little to one side: another movement for each next scene."""
    whole = after or frames
    most = 1 + ZOOM * min(1.5, whole / FPS / 5)
    share = f"(min(1.4,(on+{after})/{max(1, whole - 1)}))"
    zoom = (
        f"1+{most - 1:.4f}*{share}"
        if number % 2 == 0
        else f"max(1,{most:.4f}-{most - 1:.4f}*{share})"
    )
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
