"""Staying within the daily quota of the YouTube Data API (SPECIFICATION.md, 6.2)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..db import feed_store
from ..db.feed_store import Bucket

#: Google starts a new day at midnight Pacific Time, also in summer.
PACIFIC = ZoneInfo("America/Los_Angeles")

LIMITS: dict[Bucket, int] = {"search": 100, "general": 10_000}
#: Searches kept for when the user presses the button.
RESERVED_SEARCHES = 20
INTERVALS = (2, 3, 4, 6)

Clock = Callable[[], datetime]


def now_utc() -> datetime:
    return datetime.now(UTC)


def pacific_day(now: datetime) -> str:
    return now.astimezone(PACIFIC).date().isoformat()


def resets_at(now: datetime) -> datetime:
    tomorrow = now.astimezone(PACIFIC).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(), PACIFIC).astimezone(UTC)


def max_topics(interval_hours: int) -> int:
    """How many topics fit: every topic costs one search per sync."""
    syncs_per_day = 24 // interval_hours
    return (LIMITS["search"] - RESERVED_SEARCHES) // syncs_per_day


def fitting_interval(interval_hours: int, topics: int) -> int | None:
    """The shortest allowed interval from ``interval_hours`` up that fits all topics."""
    fitting = (i for i in INTERVALS if i >= interval_hours and topics <= max_topics(i))
    return next(fitting, None)


class TooManyTopicsError(ValueError):
    """This number of topics does not fit in the quota at this interval."""

    def __init__(self, max_topics: int, suggested_interval: int | None) -> None:
        super().__init__(f"At most {max_topics} topics fit at this interval.")
        self.max_topics = max_topics
        self.suggested_interval = suggested_interval


def validate_interval(interval_hours: int, topics: int | None = None) -> None:
    """Raise :class:`TooManyTopicsError` when the topics do not fit at this interval.

    Call this before saving a new interval. Without ``topics`` it counts the
    topics that are switched on.
    """
    count = feed_store.count_topics() if topics is None else topics
    if count > max_topics(interval_hours):
        raise TooManyTopicsError(
            max_topics(interval_hours), fitting_interval(interval_hours, count)
        )


@dataclass(frozen=True)
class Budget:
    """Counts calls. Automatic work can never use the searches kept for the user."""

    manual: bool
    clock: Clock = now_utc

    def take(self, bucket: Bucket) -> bool:
        limit = LIMITS[bucket]
        automatic = limit - RESERVED_SEARCHES if bucket == "search" else limit
        return feed_store.take_quota(
            pacific_day(self.clock()), bucket, manual=self.manual, limit=limit, automatic=automatic
        )

    def give_back(self, bucket: Bucket) -> None:
        feed_store.return_quota(pacific_day(self.clock()), bucket, manual=self.manual)
