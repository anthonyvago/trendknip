"""Generated videos for tests. Nothing is stored in the repository."""

from __future__ import annotations

import subprocess
import wave
from collections.abc import Sequence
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


def write_wav(path: Path, sound: np.ndarray, *, rate: int = 16_000) -> None:
    """Mono sound between -1 and 1, in the form that the analysis stores it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())


def write_voice(path: Path, spoken: Sequence[tuple[float, float]], *, rate: int = 16_000) -> None:
    """A tone during every word, and silence in between."""
    times = np.arange(round((spoken[-1][1] + 1) * rate)) / rate
    sound = np.zeros(times.size)
    for start, end in spoken:
        inside = (times >= start) & (times < end)
        sound[inside] = 0.5 * np.sin(2 * np.pi * 200 * times[inside])
    write_wav(path, sound, rate=rate)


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


def two_tracks(path: Path, *, default: int | None, duration_s: float = 4) -> Path:
    """A video whose first track is 300 Hz in stereo and whose second is 1000 Hz in mono."""
    marks = [
        part
        for track in (0, 1)
        for part in (f"-disposition:a:{track}", "default" if track == default else "0")
    ]
    run_ffmpeg(
        *("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30"),
        *("-f", "lavfi", "-i", "sine=frequency=300,aformat=channel_layouts=stereo"),
        *("-f", "lavfi", "-i", "sine=frequency=1000,aformat=channel_layouts=mono"),
        *("-map", "0", "-map", "1", "-map", "2", "-t", str(duration_s), *marks),
        *("-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac"),
        str(path),
    )
    return path


def pitch_of(samples: np.ndarray, *, rate: int = 48_000) -> float:
    """The strongest frequency in Hz."""
    return float(np.argmax(np.abs(np.fft.rfft(samples))) * rate / samples.size)
