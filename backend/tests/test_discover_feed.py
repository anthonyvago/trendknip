"""What the feed shows, and in which order (SPECIFICATION.md, 6.4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fake_youtube import MUSIC_CHANNEL, OWN_CHANNEL, video, video_id

from trendknip.db import feed_store
from trendknip.db.feed_store import FeedQuery, FeedSource
from trendknip.discover.youtube import parse_video

NOW = datetime(2026, 6, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)


@pytest.fixture(autouse=True)
def _database(initialised_db: int) -> None:
    pass


def save(source: str, *items: dict[str, Any], at: datetime = NOW) -> None:
    videos = [parse_video(item) for item in items]
    feed_store.save_list(source, [v.video_id for v in videos], videos, at)


def plain(*names: str) -> list[dict[str, Any]]:
    return [video(name, NOW - HOUR) for name in names]


def add(kind: Any, params: dict[str, str], at: datetime = NOW) -> str:
    return feed_store.add_source(FeedSource(kind, "", params), at).id


def query(as_of: datetime = NOW, **filters: Any) -> FeedQuery:
    return FeedQuery(as_of=as_of, default_region="NL", **filters)


def titles(as_of: datetime = NOW, now: datetime | None = None, **filters: Any) -> list[str]:
    items, total = feed_store.feed(query(as_of, **filters), now or as_of, limit=100)
    assert total == len(items)
    return [item.video.title for item in items]


class TestOrder:
    def test_one_source_keeps_the_order_of_youtube(self) -> None:
        save("popular", *plain("c", "a", "b"))
        assert titles() == ["c", "a", "b"]

    def test_several_sources_are_zipped(self) -> None:
        first, second = add("topic", {"query": "x"}), add("topic", {"query": "y"}, NOW + HOUR)
        save(second, *plain("y1", "y2"))
        save(first, *plain("x1", "x2", "x3"))
        save("popular", *plain("p1", "y2", "x1"))
        # Everyone's number one, then everyone's number two. Doubles keep their best place.
        assert titles() == ["p1", "x1", "y1", "y2", "x2", "x3"]

    def test_the_list_stands_still_for_who_is_reading(self) -> None:
        save("popular", *plain("a", "b", "c"))
        save("popular", *plain("new", "c", "a"), at=NOW + HOUR)
        assert titles(NOW, now=NOW + HOUR) == ["a", "b", "c"]
        assert titles(NOW + HOUR) == ["new", "c", "a"]
        feed_store.cleanup(NOW + HOUR)
        assert titles(NOW, now=NOW + HOUR) == ["a", "b", "c"]

    def test_old_lists_are_cleaned_up(self) -> None:
        for days in range(6):
            save("popular", *plain(f"day {days}"), at=NOW + timedelta(days=days))
        now = NOW + timedelta(days=5)
        feed_store.cleanup(now)
        # A list from longer ago reads as the oldest one still kept.
        assert titles(NOW, now=now) == ["day 3"]
        assert titles(now) == ["day 5"]

    def test_pages_have_no_gaps_or_doubles(self) -> None:
        topic = add("topic", {"query": "x"})
        save("popular", *plain(*(f"p{n}" for n in range(30))))
        save(topic, *plain(*(f"x{n}" for n in range(25)), "p3"))
        everything = titles()
        read: list[str] = []
        after = None
        while True:
            items, total = feed_store.feed(query(), NOW, limit=7, after=after)
            assert total == 55
            if not items:
                break
            read += [item.video.title for item in items]
            after = items[-1].sort_key
        assert read == everything

    def test_hiding_while_reading_does_not_skip_a_video(self) -> None:
        save("popular", *plain("a", "b", "c", "d"))
        items, _ = feed_store.feed(query(), NOW, limit=2)
        feed_store.set_mark(video_id("a"), "hidden", NOW)
        rest, _ = feed_store.feed(query(), NOW, limit=2, after=items[-1].sort_key)
        assert [item.video.title for item in rest] == ["c", "d"]


class TestFilters:
    @pytest.fixture(autouse=True)
    def _videos(self) -> None:
        save(
            "popular",
            video("music", NOW - 2 * HOUR, language="nl-NL"),
            video("film", NOW - timedelta(days=5), category="1", language="en"),
            video("free", NOW - timedelta(days=40), license="creativeCommon", language=None),
            video("short", NOW - HOUR, duration="PT59S", language="nl"),
            video("live", NOW - HOUR, duration="P0D", live="live"),
            video("planned", NOW - HOUR, duration="", live="upcoming"),
        )

    def test_everything_without_filters(self) -> None:
        assert len(titles()) == 6

    @pytest.mark.parametrize(
        ("filters", "expected"),
        [
            ({"category": "1"}, ["film"]),
            ({"days": 1}, ["music", "short", "live", "planned"]),
            ({"days": 7}, ["music", "film", "short", "live", "planned"]),
            # A broadcast has no length yet, so length says nothing about it.
            ({"min_duration_s": 60}, ["music", "film", "free", "live", "planned"]),
            ({"min_duration_s": 60, "hide_live": True}, ["music", "film", "free"]),
            ({"language": "nl"}, ["music", "short", "live", "planned"]),
            ({"language": "en"}, ["film"]),
            ({"license": "creativeCommon"}, ["free"]),
            ({"license": "youtube", "days": 7, "category": "1"}, ["film"]),
        ],
    )
    def test_filter(self, filters: dict[str, Any], expected: list[str]) -> None:
        assert titles(**filters) == expected

    def test_region_and_source(self) -> None:
        american = add("popular", {"region": "US"})
        followed = add("channel", {"channel_id": OWN_CHANNEL})
        save(american, *plain("american"))
        save(followed, *plain("followed"))
        assert titles(region="US") == ["american"]
        # The default source has no region of its own and follows the settings.
        assert "music" in titles(region="NL")
        assert "followed" not in titles(region="NL")
        assert titles(source=followed) == ["followed"]

    def test_a_source_that_is_off_is_not_shown(self) -> None:
        source = feed_store.get_source("popular")
        assert source
        source.enabled = False
        feed_store.update_source(source)
        assert titles() == []


class TestMarks:
    def test_views(self) -> None:
        save("popular", *plain("a", "b", "c", "d"))
        feed_store.set_mark(video_id("a"), "saved", NOW)
        feed_store.set_mark(video_id("c"), "saved", NOW + HOUR)
        feed_store.set_mark(video_id("b"), "hidden", NOW)
        assert titles() == ["a", "c", "d"]
        assert titles(view="saved") == ["c", "a"]
        assert titles(view="hidden") == ["b"]
        items, total = feed_store.feed(query(view="saved"), NOW, limit=1)
        rest, _ = feed_store.feed(query(view="saved"), NOW, limit=1, after=items[0].sort_key)
        assert ([i.video.title for i in rest], total) == (["a"], 2)

    def test_seen_keeps_the_other_marks(self) -> None:
        save("popular", *plain("a", "b"))
        feed_store.set_mark(video_id("a"), "saved", NOW)
        feed_store.mark_seen([video_id("a"), video_id("b")], NOW)
        marks = {i.video.title: i.mark for i in feed_store.feed(query(), NOW, limit=9)[0]}
        assert marks == {"a": "saved", "b": "seen"}

    def test_hidden_channels(self) -> None:
        save("popular", *plain("a"), video("own", NOW, channel=OWN_CHANNEL))
        feed_store.hide_channel(MUSIC_CHANNEL, NOW)
        assert titles() == ["own"]
        assert [c.channel_title for c in feed_store.list_hidden_channels()] == ["Muziekkanaal"]
        feed_store.show_channel(MUSIC_CHANNEL)
        assert titles() == ["a", "own"]

    def test_new_videos(self) -> None:
        save("popular", *plain("a", "b"))
        later = NOW + HOUR
        short = video("short", NOW, duration="PT5S")
        save("popular", *plain("new 1", "a", "new 2"), short, at=later)
        settings = query(later, min_duration_s=180)
        assert feed_store.count_new(settings, NOW, later) == 2
        feed_store.mark_seen([video_id("new 1")], later)
        assert feed_store.count_new(settings, NOW, later) == 1
        assert feed_store.count_new(settings, later, later) == 0


def test_a_stored_video_has_the_fields_of_the_contract() -> None:
    save("popular", *plain("a"), at=datetime.now(UTC))
    stored = feed_store.get_video(video_id("a"))
    assert stored
    assert set(vars(stored)) == {
        "video_id", "title", "channel_id", "channel_title", "thumbnail_url", "published_at",
        "duration_s", "view_count", "license", "live_state", "language", "first_seen_at",
        "refreshed_at",
    }  # fmt: skip
    assert feed_store.get_video("unknown0000") is None
