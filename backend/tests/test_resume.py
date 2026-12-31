"""A job survives a crash and a closed app, with a real server process."""

from __future__ import annotations

import sys
import time
import wave
from collections import Counter
from pathlib import Path

import pytest
from backend_process import FAULTY_SERVER, Backend

from trendknip.pipeline import ffmpeg
from trendknip.pipeline.transcript import Transcript

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(sys.platform != "linux", reason="looks at processes through /proc"),
]

DURATION_S = 30

#: The work of a job, in order.
STEPS = ("audio", "transcribe", "write", "reframe")


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "video.mp4"
    ffmpeg.run(
        ["-f", "lavfi", "-i", f"testsrc=s=128x72:r=5:d={DURATION_S}"]
        + ["-f", "lavfi", "-i", f"sine=d={DURATION_S}", "-shortest"]
        # The usual pixel format, so the player needs no copy of its own.
        + ["-pix_fmt", "yuv420p", str(path)]
    )
    return path


@pytest.fixture
def calls(tmp_path: Path) -> Path:
    path = tmp_path / "calls"
    path.touch()
    return path


def wait_until_called(calls: Path, name: str) -> None:
    deadline = time.monotonic() + 30
    while name not in calls.read_text().split():
        assert time.monotonic() < deadline, f"{name} was never reached"
        time.sleep(0.05)
    time.sleep(0.2)


@pytest.mark.parametrize("ending", ["kill", "close"])
@pytest.mark.parametrize("hang_at", STEPS)
def test_a_job_continues_where_it_stopped(
    trendknip_home: Path, video: Path, calls: Path, hang_at: str, ending: str
) -> None:
    with Backend(trendknip_home, FAULTY_SERVER, TK_CALLS=str(calls), TK_HANG_AT=hang_at) as backend:
        job_id = backend.analyse(backend.upload(video))
        wait_until_called(calls, hang_at)
        # Settings that change halfway are for the next job, not for this one.
        backend.api("PUT", "/settings", json={"active_provider": "ollama"})
        getattr(backend, ending)()

    with Backend(trendknip_home, FAULTY_SERVER, TK_CALLS=str(calls)) as backend:
        job = backend.wait_for(job_id, "done", "failed")
        assert job["status"] == "done", job
        assert job["progress"] == 1
        assert job["clip_count"] > 0
        assert job["provider"] == "quick"

    counts = Counter(calls.read_text().split())
    earlier = STEPS[: STEPS.index(hang_at)]
    if hang_at == "write":
        earlier = ("audio",)  # without a complete file, the text has to be made again
    assert {name: counts[name] for name in earlier} == dict.fromkeys(earlier, 1)

    work = trendknip_home / "work" / job_id
    with wave.open(str(work / "audio.wav")) as audio:
        assert audio.getnframes() / audio.getframerate() == pytest.approx(DURATION_S, abs=0.2)
    assert len(Transcript.load(work / "transcript.json").words) == 60
    assert not list(work.rglob(".tmp-*"))


def test_a_job_that_crashes_the_app_does_not_lock_the_user_out(
    trendknip_home: Path, video: Path, calls: Path
) -> None:
    options = {"TK_CALLS": str(calls), "TK_HANG_AT": "crash"}
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        job_id = backend.analyse(backend.upload(video))
        backend.process.wait(timeout=20)
    # Starting means that it says it is ready, which Backend waits for.
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        backend.process.wait(timeout=20)
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        job = backend.wait_for(job_id, "failed")
        assert job["error_code"] == "crashed"
        assert calls.read_text().split().count("transcribe") == 2

        # Trying again on purpose starts counting from zero.
        backend.api("POST", f"/jobs/{job_id}/retry")
        backend.process.wait(timeout=20)
    with Backend(trendknip_home, FAULTY_SERVER, TK_CALLS=str(calls)) as backend:
        assert backend.wait_for(job_id, "done", "failed")["status"] == "done"


def test_only_the_job_that_crashes_the_app_is_given_up(
    trendknip_home: Path, video: Path, calls: Path, tmp_path: Path
) -> None:
    """Two jobs work at the first crash. Only one of them is there again at the second."""
    bad = tmp_path / "bad"
    options = {"TK_CALLS": str(calls), "TK_CRASH_JOBS": str(bad)}
    with Backend(trendknip_home, FAULTY_SERVER, TK_HANG_AT="slow-audio", **options) as backend:
        innocent = backend.analyse(backend.upload(video))
        waiting = backend.analyse(backend.upload(video))
        guilty = backend.analyse(backend.upload(video))
        # Two may prepare at once, so this is about the first and the last.
        backend.api("POST", f"/jobs/{guilty}/first")
        backend.api("POST", f"/jobs/{waiting}/cancel")
        bad.with_name("new").write_text(guilty)
        bad.with_name("new").rename(bad)
        backend.process.wait(timeout=30)
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        backend.process.wait(timeout=30)
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        assert backend.wait_for(innocent, "done", "failed")["status"] == "done"
        assert backend.wait_for(guilty, "done", "failed")["error_code"] == "crashed"
        assert backend.api("GET", f"/jobs/{waiting}")["status"] == "cancelled"


def test_closing_the_app_is_not_a_crash(trendknip_home: Path, video: Path, calls: Path) -> None:
    options = {"TK_CALLS": str(calls), "TK_HANG_AT": "transcribe"}
    with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
        job_id = backend.analyse(backend.upload(video))
        wait_until_called(calls, "transcribe")
        backend.close()
    for times in (2, 3):
        with Backend(trendknip_home, FAULTY_SERVER, **options) as backend:
            deadline = time.monotonic() + 20
            while calls.read_text().split().count("transcribe") < times:
                assert time.monotonic() < deadline
                time.sleep(0.05)
            backend.close()
    with Backend(trendknip_home, FAULTY_SERVER, TK_CALLS=str(calls)) as backend:
        assert backend.wait_for(job_id, "done", "failed")["status"] == "done"


def children(pid: int) -> list[str]:
    return [
        child
        for listing in Path(f"/proc/{pid}/task").glob("*/children")
        for child in listing.read_text().split()
    ]


def test_cancelling_ends_ffmpeg(trendknip_home: Path, video: Path, calls: Path) -> None:
    with Backend(
        trendknip_home, FAULTY_SERVER, TK_CALLS=str(calls), TK_HANG_AT="slow-audio"
    ) as backend:
        job_id = backend.analyse(backend.upload(video))
        wait_until_called(calls, "audio")
        assert children(backend.process.pid)

        backend.api("POST", f"/jobs/{job_id}/cancel")
        job = backend.wait_for(job_id, "cancelled", "failed", "done", timeout_s=5)
        assert job["status"] == "cancelled"
        assert job["error_code"] is None
        assert children(backend.process.pid) == []
    assert not (trendknip_home / "work" / job_id / "audio.wav").exists()
