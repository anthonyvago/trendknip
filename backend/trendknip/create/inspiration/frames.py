"""Small pictures from a file that comes from outside, which is opened but never copied.

Only known kinds of files, only local ones, with a limit on their size in pixels and on the
time that every step may take. A file can be made to break or to fill the memory.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ...importers.base import ImportFailed
from ...importers.files import ACCEPTED_FORMATS
from ...pipeline import ffmpeg
from ...pipeline.reframe.scenes import CUT_FILTER, cuts_in, split_at_cuts

VIDEO_SUFFIXES = (".mp4", ".mov", ".mkv", ".webm", ".m4v")
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
TEXT_SUFFIXES = (".txt", ".md", ".srt")

#: ffmpeg's names. Never a playlist, which could open other files or addresses.
_PICTURE_FORMATS = ("png_pipe", "jpeg_pipe", "webp_pipe", "bmp_pipe", "gif", "mjpeg")
_LOCAL_ONLY = ("-protocol_whitelist", "file,pipe")

MAX_PICTURE_BYTES = 40_000_000
MAX_PIXELS = 50_000_000
MAX_TEXT_BYTES = 200_000

MOMENTS = 24
#: The longest side of what is measured, and of what is kept to show.
MEASURED_SIDE = 240
SHOWN_SIDE = 448

#: The cuts are counted in a few parts: a film of two hours would take minutes.
PARTS, PART_S = 3, 20.0
STEP_TIMEOUT_S = 25


@dataclass(frozen=True)
class Seen:
    #: RGB, at most ``SHOWN_SIDE`` pixels on the longest side.
    pictures: list[np.ndarray]
    #: How long a picture stays, in seconds. None for a still.
    shot_s: float | None = None


def open_video(file: Path) -> Seen:
    try:
        info = ffmpeg.probe(file, formats=ACCEPTED_FORMATS)
    except ffmpeg.FFmpegError as exc:
        raise ImportFailed("unreadable_media", "This video cannot be read.") from exc
    if not info.has_video or not info.width or not info.height:
        raise ImportFailed("no_picture", "The file has no picture.")
    if info.width * info.height > MAX_PIXELS:
        raise ImportFailed("unreadable_media", "The picture is too large.")
    size = _fit(info.width, info.height)
    length = max(info.duration_s, 0.04)
    moments = min(MOMENTS, max(1, round(length * 2)))
    pictures = []
    for index in range(moments):
        # Not the very start or end, which are often black or a title.
        picture = _frame(file, length * (index + 0.5) / moments, size, ACCEPTED_FORMATS)
        if picture is not None:
            pictures.append(picture)
        elif not pictures and index > 2:
            break
    if not pictures:
        raise ImportFailed("unreadable_media", "No picture of this video can be shown.")
    return Seen(pictures, _shot_length(file, info.duration_s))


def open_picture(file: Path) -> Seen:
    if file.stat().st_size > MAX_PICTURE_BYTES:
        raise ImportFailed("picture_too_large", "The file is too large.")
    try:
        info = ffmpeg.probe(file, formats=_PICTURE_FORMATS)
    except ffmpeg.FFmpegError as exc:
        raise ImportFailed("unreadable_picture", "This picture cannot be read.") from exc
    if not info.width or not info.height:
        raise ImportFailed("unreadable_picture", "This is not a picture.")
    if info.width * info.height > MAX_PIXELS:
        raise ImportFailed("picture_too_large", "The picture has too many pixels.")
    picture = _frame(file, 0, _fit(info.width, info.height), _PICTURE_FORMATS)
    if picture is None:
        raise ImportFailed("unreadable_picture", "This picture cannot be read.")
    return Seen([picture])


def read_text(file: Path) -> str:
    with file.open("rb") as handle:
        content = handle.read(MAX_TEXT_BYTES + 1)
    if len(content) > MAX_TEXT_BYTES or b"\0" in content[:4096]:
        raise ImportFailed("unreadable_text", "This is not a text, or it is too long.")
    return content.decode("utf-8", errors="replace")


def _fit(width: int, height: int) -> tuple[int, int]:
    shrink = min(1.0, SHOWN_SIDE / max(width, height))
    return max(2, round(width * shrink)), max(2, round(height * shrink))


def _frame(
    file: Path, at_s: float, size: tuple[int, int], formats: tuple[str, ...]
) -> np.ndarray | None:
    width, height = size
    command = [
        ffmpeg.ffmpeg_path(),
        *("-hide_banner", "-nostdin", "-loglevel", "error"),
        *(*_LOCAL_ONLY, "-format_whitelist", ",".join(formats), "-max_pixels", str(MAX_PIXELS)),
        *(("-ss", f"{at_s:.3f}") if at_s else ()),
        *("-i", str(file), "-map", ffmpeg.MAIN_PICTURE, "-frames:v", "1"),
        *("-vf", f"scale={width}:{height}:flags=area,format=rgb24", "-f", "rawvideo", "pipe:1"),
    ]
    try:
        data = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=STEP_TIMEOUT_S,
            check=False,
        ).stdout
    except subprocess.TimeoutExpired:
        return None
    if len(data) < width * height * 3:
        return None
    return np.frombuffer(data[: width * height * 3], np.uint8).reshape(height, width, 3)


def _shot_length(file: Path, duration_s: float) -> float | None:
    """The usual time between two cuts, from a few parts of the video."""
    if duration_s < 3:
        return None
    if duration_s <= PARTS * PART_S:
        parts = [(0.0, duration_s)]
    else:
        parts = [
            (at := duration_s * (index + 0.5) / PARTS - PART_S / 2, at + PART_S)
            for index in range(PARTS)
        ]
    shots, seen = 0, 0.0
    for start, end in parts:
        try:
            shots += _count_shots(file, start, end)
            seen += end - start
        except ffmpeg.FFmpegError:
            continue
    return seen / shots if shots else None


# --------------------------------------------------------------------------
# What is kept, and what an AI gets
# --------------------------------------------------------------------------


def jpeg(picture: np.ndarray) -> bytes:
    """Made anew from the pixels, so nothing else of the file goes along."""
    height, width = picture.shape[:2]
    return subprocess.run(
        [
            ffmpeg.ffmpeg_path(),
            *("-hide_banner", "-loglevel", "error"),
            *("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-i", "pipe:0"),
            *("-frames:v", "1", "-q:v", "4", "-f", "mjpeg", "pipe:1"),
        ],
        input=picture.tobytes(),
        capture_output=True,
        timeout=STEP_TIMEOUT_S,
        check=True,
    ).stdout


def smaller(picture: np.ndarray, side: int = MEASURED_SIDE) -> np.ndarray:
    """Every so many pixels. For measuring that is as good as a careful reduction."""
    step = max(1, -(-max(picture.shape[:2]) // side))
    return picture[::step, ::step]


def spread(pictures: list[np.ndarray], count: int) -> list[np.ndarray]:
    """Moments from the whole example, instead of only its start."""
    if len(pictures) <= count:
        return pictures
    return [pictures[int((index + 0.5) * len(pictures) / count)] for index in range(count)]


def sheet(pictures: list[np.ndarray]) -> np.ndarray:
    """A few moments next to each other. An AI takes as long for this as for one picture."""
    chosen = spread(pictures, 4 if len(pictures) >= 4 else 1)
    if len(chosen) == 1:
        return chosen[0]
    height = min(picture.shape[0] for picture in chosen)
    width = min(picture.shape[1] for picture in chosen)
    a, b, c, d = (picture[:height, :width] for picture in chosen)
    return np.concatenate([np.concatenate([a, b], axis=1), np.concatenate([c, d], axis=1)])


def _count_shots(file: Path, start_s: float, end_s: float) -> int:
    messages = ffmpeg.run(
        [
            *("-ss", f"{start_s:.4f}", "-t", f"{end_s - start_s:.4f}", "-i", str(file)),
            *("-map", ffmpeg.MAIN_PICTURE, "-vf", CUT_FILTER, "-f", "null", "-"),
        ],
        log_level="info",
    )
    return len(split_at_cuts(cuts_in(messages), end_s - start_s))
