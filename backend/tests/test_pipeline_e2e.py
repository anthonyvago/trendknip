"""From a spoken video to ranked clips: real server, ffmpeg, Whisper, and face models.

The speech comes from espeak-ng or the system, so the test needs no media in the repository. It
downloads the smallest speech model once and keeps it in the temporary directory
of the system. Without a voice or internet it is skipped.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pytest
from backend_process import Backend

from trendknip.pipeline import ffmpeg
from trendknip.pipeline.transcript import Transcript

pytestmark = [pytest.mark.slow, pytest.mark.models, pytest.mark.e2e]

SPEECH = """
The garden was quiet this morning. We walked along the river and looked at the boats.
Later we had some coffee near the old bridge.

Why do most people stop learning after school? Nobody tells you the real reason.
It takes twenty minutes a day, and ninety percent of people never start.
I tried it for thirty days, and the result was surprising.

After lunch we went back to the house. The road was long and the weather was fine.
We talked about the holidays and the food.

What is the biggest mistake you can make with money? You wait until you have enough.
A friend of mine saved five hundred euros every month, and after ten years he was free.
That is the whole secret.

In the evening it started to rain. We closed the windows and read a book.
Then everybody went to bed early.
"""


@dataclass
class Result:
    home: Path
    video: Path
    job: dict[str, Any]
    clips: list[dict[str, Any]]
    events: list[tuple[str, dict[str, Any]]]
    transcript_before: bytes

    @property
    def transcript(self) -> Transcript:
        return Transcript.load(self.home / "work" / self.job["id"] / "transcript.json")


def say(text: str, target: Path) -> None:
    """Speak with espeak-ng, or else with the voice of macOS or Windows."""
    if shutil.which("espeak-ng"):
        command = ["espeak-ng", "-v", "en-us", "-s", "150", "-w", str(target), text]
    elif sys.platform == "darwin":
        command = ["say", "-r", "160", "--data-format=LEI16@22050", "-o", str(target), text]
    elif sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Speech;"
            "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            f"$voice.SetOutputToWaveFile('{target}');"
            "$voice.Speak([Console]::In.ReadToEnd()); $voice.Dispose()"
        )
        command = ["powershell", "-NoProfile", "-Command", script]
    else:
        pytest.skip("espeak-ng is not installed.")
    subprocess.run(command, input=text, text=True, check=True)


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("media")
    speech = folder / "speech.wav"
    say(SPEECH, speech)
    target = folder / "video.mp4"
    picture = ["-f", "lavfi", "-i", "testsrc=s=640x360:r=10"]
    ffmpeg.run([*picture, "-i", str(speech), "-shortest", "-pix_fmt", "yuv420p", str(target)])
    return target


def follow(backend: Backend, job_id: str) -> Iterator[tuple[str, dict[str, Any]]]:
    with backend.http.stream("GET", f"/api/jobs/{job_id}/events", timeout=120) as response:
        name = ""
        for line in response.iter_lines():
            key, _, value = line.partition(": ")
            if key == "event":
                name = value
            elif key == "data":
                yield name, json.loads(value)


@pytest.fixture(scope="module")
def result(cached_models: Path, video: Path, tmp_path_factory: pytest.TempPathFactory) -> Result:
    """Analyse the video, with the backend killed after transcribing."""
    home = tmp_path_factory.mktemp("home")
    shutil.copytree(cached_models, home / "models")
    settings = {
        "whisper": {"model": "tiny"},
        "clips": {"min_duration_s": 10, "max_duration_s": 25, "max_clips": 3},
    }
    with Backend(home) as backend:
        backend.api("PUT", "/settings", json=settings)
        job_id = backend.analyse(backend.upload(video))
        for name, data in follow(backend, job_id):
            assert name in ("snapshot", "progress", "heartbeat"), data
            if data.get("stage") == "reframe":
                break
        backend.kill()
    transcript_before = (home / "work" / job_id / "transcript.json").read_bytes()

    with Backend(home) as backend:
        events = list(follow(backend, job_id))
        job = backend.api("GET", f"/jobs/{job_id}")
        clips = backend.api("GET", f"/jobs/{job_id}/clips")
    return Result(home, video, job, clips, events, transcript_before)


def test_the_job_finishes_after_a_crash(result: Result) -> None:
    assert result.job["status"] == "done", result.job
    assert result.job["error"] is None
    assert result.events[-1][0] in ("done", "snapshot")
    transcript = result.home / "work" / result.job["id"] / "transcript.json"
    assert transcript.read_bytes() == result.transcript_before


def test_whisper_heard_the_speech_with_word_times(result: Result) -> None:
    transcript = result.transcript
    text = transcript.text.lower()
    assert transcript.language == "en"
    assert sum(word in text for word in ("garden", "school", "money", "river", "rain")) >= 3
    starts = [word.start for word in transcript.words]
    assert starts == sorted(starts)
    assert all(word.end >= word.start for word in transcript.words)
    assert transcript.words[-1].end <= ffmpeg.probe(result.video).duration_s + 0.5
    # Real word times differ from each other; spread ones would not.
    assert len({round(word.duration, 2) for word in transcript.words}) > 5


def test_clips_are_ranked_and_explained(result: Result) -> None:
    assert 1 <= len(result.clips) <= 3
    assert result.job["clip_count"] == len(result.clips)
    assert [clip["rank"] for clip in result.clips] == list(range(1, len(result.clips) + 1))
    scores = [clip["score"] for clip in result.clips]
    assert scores == sorted(scores, reverse=True)
    for clip in result.clips:
        assert clip["title"] and clip["hook"]
        assert clip["reason"].startswith("quick:")
        assert clip["exports"] == []


def test_the_best_clip_is_about_something(result: Result) -> None:
    """The text has two parts with questions and numbers between three dull ones."""
    best = result.clips[0]
    spoken = result.transcript.text_between(best["start_word"], best["end_word"]).lower()
    assert "why" in spoken or "mistake" in spoken


def test_clips_follow_the_words(result: Result) -> None:
    duration = ffmpeg.probe(result.video).duration_s
    for clip in result.clips:
        start, end = result.transcript.time_range(clip["start_word"], clip["end_word"])
        assert 0 <= clip["start_s"] <= start + 0.3
        assert end <= clip["end_s"] <= duration + 0.05
        assert 10 <= clip["duration_s"] <= 25.05


def test_a_clip_can_be_edited_and_exported(result: Result, tmp_path: Path) -> None:
    clip = result.clips[0]
    first, last = clip["start_word"], clip["start_word"] + 8
    with Backend(result.home) as backend:
        settings = {"directory": str(tmp_path), "write_srt": True}
        backend.api("PUT", "/settings", json={"export": settings})
        backend.api(
            "PATCH",
            f"/clips/{clip['id']}",
            json={"end_word": last, "word_edits": {first + 1: "CORRECTED"}, "title": "My clip"},
        )
        task = backend.api("POST", f"/clips/{clip['id']}/export")
        while task["status"] in ("queued", "running"):
            time.sleep(0.2)
            (task,) = backend.api("GET", "/exports/tasks")

    assert task["status"] == "done", task
    exported = Path(task["export"]["path"])
    assert exported == tmp_path / "My clip_9x16.mp4"
    assert "CORRECTED" in exported.with_suffix(".srt").read_text(encoding="utf-8")
    info = ffmpeg.probe(exported)
    assert (info.width, info.height) == (1080, 1920)
    start, end = result.transcript.time_range(first, last)
    assert end - start - 0.01 <= info.duration_s <= end - start + 1


def test_pauses_disappear_and_no_word_does(cached_models: Path, tmp_path: Path) -> None:
    """A speaker who thinks for a while between sentences."""
    sentences = [
        "Why do most people stop learning after school?",
        "Nobody tells you the real reason.",
        "It takes twenty minutes a day, and ninety percent of people never start.",
        "I tried it for thirty days, and the result was surprising.",
    ]
    parts = []
    for number, (sentence, pause) in enumerate(zip(sentences, (1.6, 2.5, 0.9, 0.5), strict=True)):
        part = tmp_path / f"{number}.wav"
        say(sentence, part)
        parts += ["-i", str(part)]
        parts += ["-f", "lavfi", "-t", str(pause), "-i", "anullsrc=r=22050:cl=mono"]
    joined = "".join(f"[{number}:a]" for number in range(8))
    video = tmp_path / "video.mp4"
    ffmpeg.run(
        [
            *parts,
            *("-f", "lavfi", "-i", "testsrc=s=640x360:r=25"),
            *("-filter_complex", f"{joined}concat=n=8:v=0:a=1[a]"),
            *("-map", "8:v", "-map", "[a]", "-shortest", "-pix_fmt", "yuv420p", str(video)),
        ]
    )

    home = tmp_path / "home"
    shutil.copytree(cached_models, home / "models")
    settings = {
        "whisper": {"model": "tiny"},
        "clips": {"min_duration_s": 10, "max_duration_s": 40, "max_clips": 1},
        "export": {"pauses": "all", "directory": str(tmp_path / "out")},
    }
    with Backend(home) as backend:
        backend.api("PUT", "/settings", json=settings)
        job_id = backend.analyse(backend.upload(video))
        assert backend.wait_for(job_id, "done", "failed")["status"] == "done"
        (clip,) = backend.api("GET", f"/jobs/{job_id}/clips")
        pauses = backend.api("GET", f"/jobs/{job_id}/pauses")
        task = backend.api("POST", f"/clips/{clip['id']}/export")
        while task["status"] in ("queued", "running"):
            time.sleep(0.2)
            (task,) = backend.api("GET", "/exports/tasks")
        exported = Path(task["export"]["path"])
        # Listen to the result.
        again = backend.analyse(backend.upload(exported))
        assert backend.wait_for(again, "done", "failed")

    assert sum(pause["long"] for pause in pauses) >= 2
    removed = sum(pause["end_s"] - pause["start_s"] for pause in pauses)
    assert removed > 3
    assert clip["duration_s"] == pytest.approx(clip["end_s"] - clip["start_s"] - removed)
    assert ffmpeg.probe(exported).duration_s == pytest.approx(clip["duration_s"], abs=0.05)

    before, after = (home / "work" / job / "transcript.json" for job in (job_id, again))
    said, heard = ([w.text.lower() for w in Transcript.load(f).words] for f in (before, after))
    # The small model does not hear every word the same way twice.
    assert abs(len(said) - len(heard)) <= 2
    assert SequenceMatcher(None, said, heard).ratio() > 0.85
    silences = json.loads(after.with_name("silences.json").read_text(encoding="utf-8"))
    assert all(silence["end"] - silence["start"] < 0.5 for silence in silences)


def test_the_log_has_no_speech_or_titles(result: Result) -> None:
    log = (result.home / "logs" / "backend.log").read_text(encoding="utf-8").lower()
    assert result.job["id"] in log
    for clip in result.clips:
        assert clip["title"].lower() not in log
    assert "garden" not in log


def test_silence_has_no_speech(cached_models: Path, tmp_path: Path) -> None:
    home = tmp_path / "home"
    shutil.copytree(cached_models, home / "models")
    silent = tmp_path / "silent.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "40", str(silent)])
    with Backend(home) as backend:
        backend.api("PUT", "/settings", json={"whisper": {"model": "tiny"}})
        job_id = backend.analyse(backend.upload(silent))
        job = backend.wait_for(job_id, "done", "failed")
    assert job["error_code"] == "no_speech"
