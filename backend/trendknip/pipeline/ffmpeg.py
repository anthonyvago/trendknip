"""ffmpeg and ffprobe wrappers.

Paths never go into a filtergraph: the drive colon and backslashes of Windows
would need several rounds of escaping. Filters that read a file get a bare name,
and ffmpeg runs in the folder that holds it (``cwd``).
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Callable, Generator, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import IO, Any

import numpy as np

log = logging.getLogger(__name__)

ProgressCallback = Callable[[float], None]


class FFmpegError(RuntimeError):
    """An ffmpeg or ffprobe invocation failed."""

    def __init__(self, message: str, *, command: Sequence[str], stderr: str = "") -> None:
        super().__init__(message)
        self.command = list(command)
        self.stderr = stderr

    def __str__(self) -> str:
        base = super().__str__()
        tail = self.stderr.strip().splitlines()[-12:]
        if tail:
            return base + "\n" + "\n".join(tail)
        return base

    @property
    def disk_full(self) -> bool:
        return "No space left on device" in self.stderr


class Cancelled(RuntimeError):
    """The user cancelled the work."""


#: Transfer curves of HLG (phones) and PQ (HDR10).
HDR_TRANSFERS = ("arib-std-b67", "smpte2084")


@dataclass
class MediaInfo:
    path: Path
    duration_s: float
    has_video: bool
    has_audio: bool
    #: As displayed: rotation and non-square pixels are already applied.
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    #: ffprobe's list of container names, such as "mov,mp4,m4a,3gp,3g2,mj2".
    container: str = ""
    video_codec: str | None = None
    audio_codec: str | None = None
    #: Position in the file of the audio track to use, for ``-map 0:<index>``.
    audio_index: int = 0
    audio_count: int = 0
    pixel_format: str | None = None
    #: Labels of the colours in ffmpeg's names. None when the file does not say.
    matrix: str | None = None
    primaries: str | None = None
    transfer: str | None = None
    full_range: bool = False

    @property
    def is_hdr(self) -> bool:
        return self.transfer in HDR_TRANSFERS


#: Set by the desktop shell to the folder with the bundled programs.
ENV_FFMPEG_DIR = "TRENDKNIP_FFMPEG_DIR"


def find_program(name: str) -> str | None:
    """Locate a bundled program, or fall back to PATH during development."""
    bundled = os.environ.get(ENV_FFMPEG_DIR)
    return shutil.which(name, path=bundled) if bundled else shutil.which(name)


def ffmpeg_path() -> str:
    exe = find_program("ffmpeg")
    if not exe:
        raise FFmpegError(
            "ffmpeg was not found on PATH.",
            command=["ffmpeg"],
        )
    return exe


def ffprobe_path() -> str:
    exe = find_program("ffprobe")
    if not exe:
        raise FFmpegError(
            "ffprobe was not found on PATH.",
            command=["ffprobe"],
        )
    return exe


# --------------------------------------------------------------------------
# Probing
# --------------------------------------------------------------------------

PROBE_TIMEOUT_S = 60

#: The first video track that is not cover art, which is the one ``probe`` describes.
MAIN_PICTURE = "0:V:0"


def packet_times(path: Path) -> list[int]:
    """When each picture of a video is shown, in the order that they are stored."""
    command = [ffprobe_path(), "-v", "error", "-select_streams", "v:0"]
    command += ["-show_entries", "packet=pts", "-of", "csv=p=0", str(path)]
    try:
        proc = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
            errors="replace",
            timeout=PROBE_TIMEOUT_S,
        )
        return [int(line.strip(",")) for line in proc.stdout.split()]
    except (subprocess.SubprocessError, ValueError) as exc:
        raise FFmpegError(f"Could not read {path.name}.", command=command) from exc


def probe(path: Path, *, formats: Sequence[str] = ()) -> MediaInfo:
    """Inspect a media file. Raises :class:`FFmpegError` when it is not readable media.

    Pass ``formats`` for a file that comes from outside. Without it ffprobe goes by
    the content, and a playlist that is named .mp4 can make it open other files or
    addresses.
    """
    command = [ffprobe_path(), "-v", "error"]
    if formats:
        command += ["-format_whitelist", ",".join(formats), "-protocol_whitelist", "file"]
    command += ["-print_format", "json", "-show_format", "-show_streams", str(path)]
    try:
        proc = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            encoding="utf-8",
            errors="replace",
            timeout=PROBE_TIMEOUT_S,
        )
        data = json.loads(proc.stdout) if proc.returncode == 0 else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise FFmpegError(f"Could not read {path.name}.", command=command) from exc
    if data is None:
        raise FFmpegError(f"Could not read {path.name}.", command=command, stderr=proc.stderr)

    streams = data.get("streams", [])
    fmt = data.get("format", {})
    # Cover art in an audio file shows up as a video stream.
    video = next(
        (
            s
            for s in streams
            if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    audio = _choose_audio(streams)

    info = MediaInfo(
        path=path,
        duration_s=float(fmt.get("duration") or 0.0),
        has_video=video is not None,
        has_audio=audio is not None,
        container=fmt.get("format_name", ""),
    )
    if video is not None:
        info.width, info.height = _displayed_size(video)
        info.fps = _parse_fps(video.get("avg_frame_rate")) or _parse_fps(video.get("r_frame_rate"))
        info.video_codec = video.get("codec_name")
        info.pixel_format = video.get("pix_fmt")
        info.matrix = _label(video.get("color_space"))
        info.primaries = _label(video.get("color_primaries"))
        info.transfer = _label(video.get("color_transfer"))
        info.full_range = video.get("color_range") == "pc"
    if audio is not None:
        info.audio_codec = audio.get("codec_name")
        info.audio_index = audio["index"]
        info.audio_count = sum(s.get("codec_type") == "audio" for s in streams)
    return info


def _label(value: str | None) -> str | None:
    return None if value in (None, "", "unknown", "reserved") else value


def _choose_audio(streams: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The track to listen to: marked as default, then with the most channels.

    The same choice for the transcript, the player, and the export. Left to themselves
    ffmpeg's options each choose differently.
    """
    # Without a codec name ffmpeg cannot decode it, such as Apple's spatial audio.
    tracks = [s for s in streams if s.get("codec_type") == "audio" and s.get("codec_name")]
    return max(
        tracks,
        key=lambda s: (s.get("disposition", {}).get("default", 0), s.get("channels", 0)),
        default=None,
    )


def _displayed_size(stream: dict[str, Any]) -> tuple[int | None, int | None]:
    try:
        width, height = int(stream["width"]), int(stream["height"])
    except (KeyError, TypeError, ValueError):
        return None, None

    ratio = _parse_ratio(stream.get("sample_aspect_ratio"), separator=":")
    if ratio:
        width = round(width * ratio)
    rotation = next((s["rotation"] for s in stream.get("side_data_list", []) if "rotation" in s), 0)
    return (height, width) if round(float(rotation)) % 180 == 90 else (width, height)


def _parse_ratio(text: str | None, *, separator: str) -> float | None:
    """Convert "30000/1001" or "4:3" to a number. None when it is missing or zero."""
    try:
        return float(Fraction((text or "").replace(separator, "/"))) or None
    except (ValueError, ZeroDivisionError):
        return None


def _parse_fps(rate: str | None) -> float | None:
    return _parse_ratio(rate, separator="/")


# --------------------------------------------------------------------------
# Running
# --------------------------------------------------------------------------

#: How often a running process is checked for progress and cancellation.
POLL_S = 0.2


@lru_cache(maxsize=1)
def _graph_option() -> str:
    """The option that reads a filtergraph from a file. It changed in ffmpeg 7."""
    banner = subprocess.run(
        [ffmpeg_path(), "-hide_banner", "-version"],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
        errors="replace",
    ).stdout
    version = re.match(r"ffmpeg version n?(\d+)", banner)
    old = version is not None and int(version[1]) < 7
    return "-filter_complex_script" if old else "-/filter_complex"


def graph_args(graph: str, file: Path) -> list[str]:
    """Pass a filtergraph through a file, because Windows limits a command to 32K characters."""
    file.write_text(graph, encoding="utf-8")
    return [_graph_option(), str(file)]


def run(
    args: Sequence[str],
    *,
    total_duration_s: float | None = None,
    on_progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
    cwd: Path | None = None,
    log_level: str = "error",
) -> str:
    """Run ffmpeg to completion and return what it logged.

    ``args`` excludes the executable name and the flags this function supplies.
    ``on_progress`` receives a fraction of ``total_duration_s`` and is called on the
    calling thread. Raises :class:`Cancelled` when ``cancelled`` returns True; the
    process is gone by then.
    """
    command = [
        ffmpeg_path(),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-loglevel",
        log_level,
        "-nostats",
        "-progress",
        "pipe:1",
        *args,
    ]
    if cancelled is not None and cancelled():
        raise Cancelled("Cancelled.")
    log.debug("ffmpeg %s", " ".join(command[1:]))
    position = _Position()

    # A file for the log: a pipe that nobody reads would block ffmpeg when full.
    with tempfile.TemporaryFile() as log_file:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=log_file,
            cwd=str(cwd) if cwd else None,
        )
        assert proc.stdout is not None
        reader = threading.Thread(target=position.follow, args=(proc.stdout,), daemon=True)
        reader.start()
        try:
            while True:
                try:
                    proc.wait(timeout=POLL_S)
                    break
                except subprocess.TimeoutExpired:
                    if cancelled is not None and cancelled():
                        raise Cancelled("Cancelled.") from None
                    if on_progress and total_duration_s:
                        on_progress(max(0.0, min(1.0, position.seconds / total_duration_s)))
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            reader.join()
            proc.stdout.close()
        log_file.seek(0)
        output = log_file.read().decode("utf-8", errors="replace")

    if proc.returncode != 0:
        raise FFmpegError(
            f"ffmpeg exited with code {proc.returncode}.", command=command, stderr=output
        )
    if on_progress:
        on_progress(1.0)
    return output


class _Position:
    """How far ffmpeg has come, read from its ``-progress`` output."""

    seconds = 0.0

    def follow(self, stream: IO[bytes]) -> None:
        for line in stream:
            key, _, value = line.strip().partition(b"=")
            # "N/A" until the first frame is written.
            if key == b"out_time_us" and value.lstrip(b"-").isdigit():
                self.seconds = int(value) / 1_000_000


def read_frames(
    video: Path,
    *,
    start_s: float,
    end_s: float,
    fps: float,
    width: int,
    height: int,
    also: str | None = None,
    messages: Callable[[str], object] | None = None,
) -> Generator[tuple[float, np.ndarray]]:
    """Yield ``(seconds since start_s, RGB image)``, scaled to ``width`` x ``height``.

    Uses the same seeking, rotation, and timing as the export, so what is measured
    here lines up with what is rendered later. Also for a variable frame rate.

    ``also`` are filters for a second look at every frame, without decoding it again. What
    they report goes to ``messages`` after the last image.
    """
    # round=up shows at each moment the frame that is on screen then.
    images = f"fps={fps}:start_time=0:round=up,scale={width}:{height},format=rgb24"
    if also is None:
        outputs = ["-map", MAIN_PICTURE, "-vf", images, "-f", "rawvideo", "pipe:1"]
    else:
        graph = f"[{MAIN_PICTURE}]split[a][b];[a]{images}[images];[b]{also}[also]"
        outputs = ["-filter_complex", graph, "-map", "[images]", "-f", "rawvideo", "pipe:1"]
        outputs += ["-map", "[also]", "-f", "null", "-"]
    command = [
        ffmpeg_path(),
        *("-hide_banner", "-nostdin", "-nostats", "-y"),
        *("-loglevel", "error" if also is None else "info"),
        *("-ss", f"{start_s:.4f}", "-t", f"{end_s - start_s:.4f}", "-i", str(video)),
        *outputs,
    ]
    size = width * height * 3
    # A file for the messages: a pipe that nobody reads would block ffmpeg when full.
    with tempfile.TemporaryFile() as log_file:
        proc = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log_file
        )
        assert proc.stdout is not None
        try:
            index = 0
            while len(data := proc.stdout.read(size)) == size:
                yield index / fps, np.frombuffer(data, dtype=np.uint8).reshape(height, width, 3)
                index += 1
            if messages:
                proc.wait()
        finally:
            proc.kill()
            proc.wait()
            proc.stdout.close()
        if messages:
            log_file.seek(0)
            messages(log_file.read().decode("utf-8", errors="replace"))
