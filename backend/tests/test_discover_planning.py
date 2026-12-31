"""The quota is a hard limit: Google refuses everything above it until midnight."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from trendknip.db import feed_store
from trendknip.discover import planning
from trendknip.discover.planning import Budget, TooManyTopicsError


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


@pytest.mark.parametrize(
    ("moment", "day"),
    [
        # Winter: UTC-8. Summer: UTC-7.
        ("2026-01-15T07:59:59+00:00", "2026-01-14"),
        ("2026-01-15T08:00:00+00:00", "2026-01-15"),
        ("2026-07-15T06:59:59+00:00", "2026-07-14"),
        ("2026-07-15T07:00:00+00:00", "2026-07-15"),
        # The clock goes forward on 8 March 2026 and back on 1 November 2026.
        ("2026-03-08T08:00:00+00:00", "2026-03-08"),
        ("2026-03-09T06:59:59+00:00", "2026-03-08"),
        ("2026-03-09T07:00:00+00:00", "2026-03-09"),
        ("2026-11-02T07:59:59+00:00", "2026-11-01"),
        ("2026-11-02T08:00:00+00:00", "2026-11-02"),
    ],
)
def test_the_day_changes_at_midnight_pacific_time(moment: str, day: str) -> None:
    assert planning.pacific_day(at(moment)) == day


@pytest.mark.parametrize(
    ("moment", "reset"),
    [
        ("2026-03-08T08:00:00+00:00", "2026-03-09T07:00:00+00:00"),  # a day of 23 hours
        ("2026-11-01T07:00:00+00:00", "2026-11-02T08:00:00+00:00"),  # a day of 25 hours
    ],
)
def test_reset_time_on_days_the_clock_changes(moment: str, reset: str) -> None:
    assert planning.resets_at(at(moment)) == at(reset)


def test_topics_per_interval() -> None:
    assert {i: planning.max_topics(i) for i in planning.INTERVALS} == {2: 6, 3: 10, 4: 13, 6: 20}


def test_suggests_the_shortest_interval_that_fits() -> None:
    planning.validate_interval(3, topics=10)
    for topics, suggestion in ((11, 4), (14, 6), (21, None)):
        with pytest.raises(TooManyTopicsError) as caught:
            planning.validate_interval(3, topics=topics)
        assert (caught.value.max_topics, caught.value.suggested_interval) == (10, suggestion)


class TestBudget:
    now = datetime(2026, 6, 1, 12, tzinfo=UTC)

    def take_all(self, budget: Budget, bucket: feed_store.Bucket = "search") -> int:
        taken = 0
        while budget.take(bucket):
            taken += 1
        return taken

    def test_automatic_work_leaves_the_reserve(self, initialised_db: int) -> None:
        automatic, manual = Budget(False, lambda: self.now), Budget(True, lambda: self.now)
        assert self.take_all(automatic) == 80
        assert self.take_all(manual) == 20
        assert feed_store.quota_used("2026-06-01") == {"search": 100, "general": 0}

    def test_using_the_reserve_does_not_cost_automatic_work(self, initialised_db: int) -> None:
        automatic, manual = Budget(False, lambda: self.now), Budget(True, lambda: self.now)
        for _ in range(20):
            assert manual.take("search")
        assert self.take_all(automatic) == 80
        assert not manual.take("search")

    def test_a_new_day_starts_at_zero(self, initialised_db: int) -> None:
        moment = [datetime(2026, 11, 2, 7, 59, tzinfo=UTC)]
        budget = Budget(True, lambda: moment[0])
        assert self.take_all(budget) == 100
        moment[0] = datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
        assert budget.take("search")

    def test_the_other_calls_have_their_own_limit(
        self, initialised_db: int, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(planning.LIMITS, "general", 3)
        assert self.take_all(Budget(False, lambda: self.now), "general") == 3
        assert Budget(False, lambda: self.now).take("search")

    def test_a_call_that_never_left_is_returned(self, initialised_db: int) -> None:
        # Taken just before midnight in California, returned just after.
        moment = [datetime(2026, 6, 2, 6, 59, 59, tzinfo=UTC)]
        budget = Budget(True, lambda: moment[0])
        day = budget.take("search")
        assert day == "2026-06-01"
        moment[0] += timedelta(seconds=2)
        budget.take("search")
        budget.give_back("search", day)
        assert feed_store.quota_used("2026-06-01")["search"] == 0
        assert feed_store.quota_used("2026-06-02")["search"] == 1

    def test_simultaneous_calls_cannot_pass_the_limit(self, initialised_db: int) -> None:
        budget = Budget(False, lambda: self.now)
        with ThreadPoolExecutor(8) as pool:
            taken = [day for day in pool.map(lambda _: budget.take("search"), range(120)) if day]
        assert len(taken) == 80
