"""Audio and silences, with real ffmpeg on generated sound."""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import pytest

from trendknip.pipeline import ffmpeg, prepare

pytestmark = pytest.mark.slow


@pytest.fixture
def sound(tmp_path: Path) -> Path:
    """One second of silence, two of tone, one of silence."""
    path = tmp_path / "sound.wav"
    tone = "sine=frequency=440:duration=2,adelay=1000:all=1,apad=pad_dur=1"
    ffmpeg.run(["-f", "lavfi", "-i", tone, "-ar", "48000", str(path)])
    return path


def test_audio_and_silences(sound: Path, tmp_path: Path) -> None:
    folder = tmp_path / (
        "work's map, with signs" if sys.platform == "win32" else "work's map, with: signs"
    )
    seen: list[float] = []
    audio = prepare.extract_audio(
        sound, folder / "audio.wav", duration_s=4, on_progress=seen.append
    )
    with wave.open(str(audio)) as result:
        assert (result.getframerate(), result.getnchannels()) == (16_000, 1)
        assert result.getnframes() / 16_000 == pytest.approx(4, abs=0.05)
    assert seen[-1] == 1.0

    first, last = prepare.detect_silences(audio, duration_s=4)
    assert (first.start, first.end) == (pytest.approx(0, abs=0.05), pytest.approx(1, abs=0.1))
    assert (last.start, last.end) == (pytest.approx(3, abs=0.1), 4)
    assert [path.name for path in folder.iterdir()] == ["audio.wav"]


def test_audio_that_starts_late_keeps_its_place(sound: Path, tmp_path: Path) -> None:
    """Otherwise every caption comes too early."""
    video = tmp_path / "late.mkv"
    picture = ["-f", "lavfi", "-i", "color=black:s=64x64:d=6"]
    ffmpeg.run([*picture, "-itsoffset", "2", "-i", str(sound), str(video)])
    audio = prepare.extract_audio(video, tmp_path / "audio.wav")
    first = prepare.detect_silences(audio, duration_s=6)[0]
    assert first.end == pytest.approx(3, abs=0.1)


def test_cancelling_leaves_nothing_behind(tmp_path: Path) -> None:
    endless = tmp_path / "long.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono", "-t", "5000", str(endless)])
    calls = 0

    def cancelled() -> bool:
        nonlocal calls
        calls += 1
        return True

    folder = tmp_path / "work"
    with pytest.raises(ffmpeg.Cancelled):
        prepare.extract_audio(
            endless,
            folder / "audio.wav",
            duration_s=5_000,
            on_progress=lambda _: None,
            cancelled=cancelled,
        )
    assert calls == 1
    assert list(folder.iterdir()) == []


def test_a_broken_file_is_an_error(tmp_path: Path) -> None:
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"nothing useful")
    with pytest.raises(ffmpeg.FFmpegError):
        prepare.extract_audio(broken, tmp_path / "work" / "audio.wav")
    assert not (tmp_path / "work" / "audio.wav").exists()
