"""Who may look for faces first, and what a crash during that leads to."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from trendknip.pipeline import ffmpeg, framing_turns
from trendknip.pipeline.framing_turns import Turns, Urgency, gave_up, note_crashes, noting


class Worker:
    def __init__(self, turns: Turns, key: str, urgency: Urgency) -> None:
        self.inside, self.release, self.stop = (threading.Event() for _ in range(3))
        self.cancelled = False

        def run() -> None:
            try:
                with turns.take(key, urgency, self.stop.is_set) as stopped:
                    self.inside.set()
                    while not self.release.is_set():
                        if stopped():
                            raise ffmpeg.Cancelled("stop")
                        time.sleep(0.005)
            except ffmpeg.Cancelled:
                self.cancelled = True

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        time.sleep(0.05)

    def end(self) -> None:
        self.release.set()
        self.thread.join(5)
        assert not self.thread.is_alive()


def until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.005)


def test_the_clip_on_the_screen_goes_first() -> None:
    turns = Turns()
    ahead = Worker(turns, "a", Urgency.AHEAD)
    export = Worker(turns, "b", Urgency.EXPORT)
    # What was done ahead of time gives way at once.
    until(lambda: ahead.cancelled)
    assert export.inside.wait(5)
    again = Worker(turns, "a", Urgency.AHEAD)
    first, second = Worker(turns, "c", Urgency.OPEN), Worker(turns, "d", Urgency.OPEN)
    assert not export.cancelled  # an export is not started over
    export.end()
    assert second.inside.wait(5)  # the last one opened
    assert not first.inside.is_set()
    second.end()
    assert first.inside.wait(5)
    first.end()
    assert again.inside.wait(5)
    again.end()


def test_the_same_clip_is_waited_for() -> None:
    turns = Turns()
    ahead, opened = Worker(turns, "a", Urgency.AHEAD), Worker(turns, "a", Urgency.OPEN)
    ahead.end()
    assert not ahead.cancelled
    assert opened.inside.wait(5)
    opened.end()


def test_cancelling_and_closing() -> None:
    turns = Turns()
    busy, waiting = Worker(turns, "a", Urgency.OPEN), Worker(turns, "b", Urgency.OPEN)
    waiting.stop.set()
    waiting.thread.join(5)
    assert waiting.cancelled
    another = Worker(turns, "c", Urgency.EXPORT)
    turns.close()
    busy.thread.join(5)
    another.thread.join(5)
    assert busy.cancelled and another.cancelled


def test_a_clip_that_stops_the_app_twice_is_left_alone(
    trendknip_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = framing_turns.paths.job_work_dir("job") / "crops" / "clip.json"
    cache.parent.mkdir(parents=True)
    trying = cache.with_suffix(framing_turns.TRYING)

    def crash() -> None:
        """The note stays when the process is gone."""
        with noting(cache):
            left = trying.read_bytes()
        trying.write_bytes(left)

    assert not note_crashes()
    crashed = cache.with_suffix(framing_turns.CRASHED)
    for times in (1, 2):
        assert not gave_up(cache)
        saved = crashed.read_bytes() if crashed.exists() else None
        crash()
        if saved is not None:
            crashed.write_bytes(saved)
        assert note_crashes()
        assert framing_turns._crashes(crashed) == times or saved is not None
        assert not trying.exists()
    assert gave_up(cache)
    # Another version can do better.
    monkeypatch.setattr(framing_turns, "__version__", "99.0.0")
    assert not gave_up(cache)

    # Stopping on request is not a crash, and a success forgets the earlier ones.
    with pytest.raises(ffmpeg.Cancelled), noting(cache):
        raise ffmpeg.Cancelled("stop")
    assert not trying.exists()
    with noting(cache):
        pass
    assert not crashed.exists()
