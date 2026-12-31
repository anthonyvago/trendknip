"""How much longer it takes, without guessing."""

from __future__ import annotations

import pytest

from trendknip.pipeline import pace


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [100.0]
    monkeypatch.setattr(pace.time, "monotonic", lambda: now[0])
    return now


def test_says_nothing_too_early(clock: list[float]) -> None:
    pacer = pace.Pace()
    clock[0] += 5
    assert pacer.seconds_left(0.5) is None, "too short"
    clock[0] += 60
    assert pace.Pace().seconds_left(0.0) is None
    pacer = pace.Pace()
    clock[0] += 60
    assert pacer.seconds_left(0.01) is None, "too little done"


def test_the_rest_takes_as_long_as_the_start(clock: list[float]) -> None:
    pacer = pace.Pace()
    clock[0] += 60
    assert pacer.seconds_left(0.25) == pytest.approx(180)


def test_what_was_done_before_does_not_count(clock: list[float]) -> None:
    pacer = pace.Pace()
    pacer.restart(0.5)
    clock[0] += 60
    assert pacer.seconds_left(0.75) == pytest.approx(60)


def test_starting_over(clock: list[float]) -> None:
    pacer = pace.Pace()
    clock[0] += 60
    pacer.seconds_left(0.5)
    assert pacer.seconds_left(0.0) is None
    clock[0] += 60
    assert pacer.seconds_left(0.5) == pytest.approx(60)
