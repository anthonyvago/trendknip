"""A website that refused stays alone, also after a restart and with a strange clock."""

from __future__ import annotations

import sqlite3
import time
from datetime import datetime

import pytest

from trendknip.db import connection
from trendknip.importers import refusals

pytestmark = pytest.mark.usefixtures("initialised_db")

SITE = refusals.YOUTUBE


class Clock:
    def __init__(self) -> None:
        self.now, self.running = 1_800_000_000.0, 1000.0

    def pass_time(self, seconds: float) -> None:
        self.now += seconds
        self.running += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    fake = type("Time", (), {"time": lambda: clock.now, "monotonic": lambda: clock.running})
    monkeypatch.setattr(refusals, "time", fake)
    return clock


def minutes() -> float:
    return refusals.seconds_left(SITE) / 60


def restart(clock: Clock) -> None:
    clock.running = 5.0  # this clock starts again with the computer
    refusals.load()


def test_longer_every_time_until_something_works(clock: Clock) -> None:
    assert refusals.paused_until(SITE) is None
    lengths = []
    for _ in range(6):
        refusals.refused(SITE)
        lengths.append(minutes())
        clock.pass_time(minutes() * 60)
        assert minutes() == 0
    assert lengths == [5, 10, 20, 40, 60, 60]
    refusals.accepted(SITE)
    refusals.refused(SITE)
    assert minutes() == 5
    assert refusals.seconds_left("example.org") == 0


def test_a_restart_is_no_way_around_it(clock: Clock) -> None:
    refusals.refused(SITE)
    clock.pass_time(300)
    refusals.refused(SITE)
    clock.pass_time(120)
    restart(clock)
    assert minutes() == pytest.approx(8)
    clock.pass_time(480)
    restart(clock)
    assert minutes() == 0
    refusals.refused(SITE)
    assert minutes() == 20  # it still knows how long the last one was

    refusals.accepted(SITE)
    restart(clock)
    assert minutes() == 0


def test_a_day_later_it_is_the_first_again(clock: Clock) -> None:
    for _ in range(3):
        refusals.refused(SITE)
    clock.pass_time(refusals.FORGET_S + 3601)
    restart(clock)
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM website_rests").fetchone()[0] == 0
    refusals.refused(SITE)
    assert minutes() == 5


def test_a_clock_that_was_set_back_does_not_make_it_endless(clock: Clock) -> None:
    refusals.refused(SITE)
    clock.now -= 365 * 24 * 3600
    # While the app runs, the other clock counts on.
    assert minutes() == 5
    clock.pass_time(300)
    assert minutes() == 0

    refusals.refused(SITE)
    clock.now -= 365 * 24 * 3600
    restart(clock)
    assert minutes() == 10
    clock.pass_time(240)
    # Every restart counts on, instead of beginning again.
    restart(clock)
    assert minutes() == pytest.approx(6)
    clock.pass_time(360)
    restart(clock)
    assert minutes() == 0


def test_a_clock_that_was_set_forward_ends_it(clock: Clock) -> None:
    refusals.refused(SITE)
    clock.now += 3600
    assert minutes() == 0


def test_a_full_disk_does_not_forget_it_now(clock: Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    def full() -> None:
        raise sqlite3.OperationalError("database or disk is full")

    with monkeypatch.context() as patch:
        patch.setattr(refusals, "connection", full)
        refusals.refused(SITE)
        assert minutes() == 5
        refusals.accepted(SITE)
        assert minutes() == 0


def test_the_moment_for_the_user() -> None:
    refusals.refused(SITE)
    moment = refusals.paused_until(SITE)
    assert moment is not None
    assert moment.endswith("+00:00")
    assert datetime.fromisoformat(moment).timestamp() - time.time() == pytest.approx(300, abs=2)
