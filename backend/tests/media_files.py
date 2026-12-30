"""Generated videos for tests. Nothing is stored in the repository."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from trendknip.pipeline import ffmpeg


def run_ffmpeg(*args: str) -> bytes:
    """Run ffmpeg quietly and return what it writes to standard output."""
    command = [ffmpeg.ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", *args]
    return subprocess.run(command, check=True, capture_output=True).stdout


def make_video(
    path: Path,
    *,
    size: str = "1280x720",
    fps: str = "30",
    duration_s: float = 10,
    video: str = "testsrc2",
    sound: str = "sine=frequency=440",
    options: tuple[str, ...] = ("-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac"),
) -> Path:
    run_ffmpeg(
        *("-f", "lavfi", "-i", f"{video}{':' if '=' in video else '='}size={size}:rate={fps}"),
        *("-f", "lavfi", "-i", sound),
        *("-t", str(duration_s), "-pix_fmt", "yuv420p", *options, str(path)),
    )
    return path


def make_audio(path: Path, *, duration_s: float = 5) -> Path:
    run_ffmpeg("-f", "lavfi", "-i", "sine=frequency=440", "-t", str(duration_s), str(path))
    return path


def frame_at(video: Path, seconds: float) -> np.ndarray:
    """One frame as an RGB array."""
    info = ffmpeg.probe(video)
    assert info.width and info.height
    data = run_ffmpeg(
        *("-ss", str(seconds), "-i", str(video), "-frames:v", "1"),
        *("-f", "rawvideo", "-pix_fmt", "rgb24", "-"),
    )
    return np.frombuffer(data, dtype=np.uint8).reshape(info.height, info.width, 3).astype(int)


def samples_of(media: Path, *, rate: int = 48_000) -> np.ndarray:
    """The sound as mono samples between -1 and 1."""
    data = run_ffmpeg("-i", str(media), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-")
    return np.frombuffer(data, dtype=np.float32)


def loudness_of(media: Path) -> float:
    """Integrated loudness in LUFS, measured with another filter than the export uses."""
    text = ffmpeg.run(
        ["-i", str(media), "-vn", "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
        log_level="info",
    )
    summary = text[text.rindex("Integrated loudness") :]
    return float(summary.split("I:")[1].split("LUFS")[0])
