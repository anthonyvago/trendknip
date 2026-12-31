"""Syncing, the 30-day rule, and staying within the quota, with a clock we control."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fake_youtube import MUSIC_CHANNEL, OWN_CHANNEL, FakeYouTube, error, example, video, video_id
from fastapi.testclient import TestClient

from trendknip import app as app_module
from trendknip import config, db
from trendknip.db import feed_store
from trendknip.db.feed_store import FeedQuery, FeedSource
from trendknip.discover import planning
from trendknip.discover.service import Discover
from trendknip.security import Security

START = datetime(2026, 6, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def fake(initialised_db: int, clock: Clock, monkeypatch: pytest.MonkeyPatch) -> FakeYouTube:
    monkeypatch.setenv("TRENDKNIP_SECRET_YOUTUBE_API_KEY", "AIza-test-key-0123456789")
    return example(clock)


@pytest.fixture
async def service(clock: Clock, fake: FakeYouTube) -> AsyncIterator[Discover]:
    service = Discover(clock, fake.client)
    yield service
    await service.stop()


async def tick(service: Discover) -> None:
    await service.tick()
    await service.wait()


async def sync(service: Discover, *source_ids: str, manual: bool = True) -> None:
    service.request_sync(source_ids or [s.id for s in feed_store.list_sources()], manual=manual)
    await service.wait()


def add_topic(query: str = "AI") -> FeedSource:
    return feed_store.add_source(FeedSource("topic", query, {"query": query}), START)


def titles(now: datetime, **filters: Any) -> list[str]:
    items, _ = feed_store.feed(FeedQuery(as_of=now, default_region="NL", **filters), now, limit=500)
    return [item.video.title for item in items]


def count(table: str) -> int:
    with db.connection() as conn:
        result: int = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    return result


class TestSync:
    async def test_the_first_start_fills_the_feed(self, service: Discover, clock: Clock) -> None:
        await tick(service)
        assert titles(clock.now)[:2] == ["Hoe bouw je een bedrijf met <b>AI</b> & weinig geld?"] + [
            "Korte clip"
        ]
        source = feed_store.list_sources()[0]
        assert (source.kind, source.last_error) == ("popular", None)
        assert source.last_synced_at == feed_store.stamp(START)

    async def test_popular_follows_the_region_of_the_settings(
        self, service: Discover, clock: Clock
    ) -> None:
        settings = config.load()
        settings.discover.region = "US"
        config.save(settings)
        await tick(service)
        assert titles(clock.now)[0] == "Nieuwe single 40"

    async def test_nothing_without_a_key(
        self, service: Discover, fake: FakeYouTube, monkeypatch: pytest.MonkeyPatch, clock: Clock
    ) -> None:
        monkeypatch.delenv("TRENDKNIP_SECRET_YOUTUBE_API_KEY")
        monkeypatch.setattr(config, "_keyring", lambda: None)
        await tick(service)
        assert not fake.requests

    async def test_topics_and_channels(self, service: Discover, clock: Clock) -> None:
        topic = add_topic()
        channel = feed_store.add_source(
            FeedSource("channel", "Old name", {"channel_id": OWN_CHANNEL}), START
        )
        await sync(service)
        assert titles(clock.now, source=topic.id)[:2] == ["AI-nieuws 1", "AI-nieuws 2"]
        assert titles(clock.now, source=channel.id)[0] == "Aflevering 1"
        renamed = feed_store.get_source(channel.id)
        assert renamed and renamed.label == "Eigen kanaal"

    async def test_one_failing_source_does_not_stop_the_others(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        lost = feed_store.add_source(
            FeedSource("channel", "Gone", {"channel_id": "UC" + "x" * 22}), START
        )
        topic = add_topic()
        fake.interfere = lambda method, params: (
            error(500, "backendError") if "chart" in params else None
        )
        await sync(service)
        errors = {s.id: s.last_error for s in feed_store.list_sources()}
        assert errors == {"popular": "youtube_error", lost.id: "channel_not_found", topic.id: None}
        assert titles(clock.now, source=topic.id)

    async def test_a_bad_key_stops_after_one_call(
        self, service: Discover, fake: FakeYouTube
    ) -> None:
        add_topic()
        fake.interfere = lambda *_: error(400, "badRequest", "API_KEY_INVALID")
        await sync(service)
        assert len(fake.requests) == 1
        assert {s.last_error for s in feed_store.list_sources()} == {"key_invalid"}

    async def test_no_more_searches_does_not_stop_the_rest(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        for name in ("a", "b", "c"):
            add_topic(name)
        fake.interfere = lambda method, _: (
            error(403, "quotaExceeded") if method == "search" else None
        )
        await sync(service)
        assert fake.calls["search"] == 1
        assert titles(clock.now)

    async def test_offline_keeps_the_feed_and_the_last_good_time(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        before = titles(clock.now)

        def no_connection(*_: Any) -> None:
            raise httpx.ConnectError("no route")

        fake.interfere = no_connection
        clock.now += 3 * HOUR
        await tick(service)
        source = feed_store.list_sources()[0]
        assert source.last_error == "offline"
        assert source.last_synced_at == feed_store.stamp(START)
        assert titles(clock.now) == before

        # Tries again soon, but not on every tick.
        attempts = len(fake.requests)
        clock.now += timedelta(minutes=1)
        await tick(service)
        assert len(fake.requests) == attempts
        fake.interfere = lambda *_: None
        clock.now += timedelta(minutes=5)
        await tick(service)
        assert feed_store.list_sources()[0].last_error is None

    async def test_one_sync_at_a_time(self, service: Discover, fake: FakeYouTube) -> None:
        service.request_sync(["popular"], manual=True)
        first = service._sync
        await asyncio.sleep(0)
        service.request_sync(["popular"], manual=True)
        assert service._sync is first
        await service.wait()
        assert fake.calls["videos"] == 1

    async def test_a_source_added_during_a_sync_gets_its_turn(self, service: Discover) -> None:
        service.request_sync(["popular"], manual=True)
        await asyncio.sleep(0)
        topic = add_topic()
        service.request_sync([topic.id], manual=True)
        await service.wait()
        synced = feed_store.get_source(topic.id)
        assert synced and synced.last_synced_at

    async def test_a_source_deleted_during_a_sync(
        self, service: Discover, fake: FakeYouTube
    ) -> None:
        topic = add_topic()

        def delete(method: str, _: Any) -> None:
            if method == "search":
                feed_store.delete_source(topic.id)

        fake.interfere = delete
        await sync(service, topic.id)
        assert count("feed_videos") == 0

    async def test_removed_videos_leave_the_feed(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        topic = add_topic()
        await sync(service, topic.id)
        gone = fake.topics["AI"][0]
        search_only = fake.topics["AI"]
        fake.topics["AI"] = search_only[1:]
        fake.interfere = lambda method, _: (
            httpx.Response(200, json={"items": [{"id": {"videoId": i["id"]}} for i in search_only]})
            if method == "search"
            else None
        )
        clock.now += HOUR
        await sync(service, topic.id)
        assert feed_store.get_video(gone["id"]) is None
        assert titles(clock.now)[0] == "AI-nieuws 2"

    async def test_an_empty_answer_empties_the_list(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        fake.popular["NL"] = []
        clock.now += 3 * HOUR
        await tick(service)
        assert titles(clock.now) == []


class TestSchedule:
    async def test_syncs_every_interval_and_not_in_between(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        for _ in range(24 * 6):
            await tick(service)
            clock.now += timedelta(minutes=10)
        assert fake.calls["videos"] == 8

    async def test_waking_up_gives_one_sync(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        clock.now += timedelta(days=2, hours=5)
        for _ in range(5):
            await tick(service)
        assert fake.calls["videos"] == 2

    async def test_a_restart_does_not_sync_again(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        clock.now += HOUR
        restarted = Discover(clock, fake.client)
        await tick(restarted)
        assert fake.calls["videos"] == 1
        clock.now += 2 * HOUR
        await tick(restarted)
        assert fake.calls["videos"] == 2

    @pytest.mark.parametrize("jump", [timedelta(days=-400), timedelta(hours=-5), timedelta(days=3)])
    async def test_a_changed_clock_gives_one_sync(
        self, service: Discover, fake: FakeYouTube, clock: Clock, jump: timedelta
    ) -> None:
        await tick(service)
        clock.now += jump
        for _ in range(5):
            await tick(service)
        assert fake.calls["videos"] == 2

    async def test_a_day_of_ten_topics_fits(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        for n in range(10):
            add_topic(f"t{n}")
        # From midnight to midnight in California.
        clock.now = datetime(2026, 6, 2, 7, tzinfo=UTC)
        while planning.pacific_day(clock.now) == "2026-06-02":
            await tick(service)
            clock.now += timedelta(minutes=30)
        assert fake.calls["search"] == 80
        assert feed_store.quota_used("2026-06-02")["search"] == 80

    async def test_too_many_topics_for_the_interval_sync_less_often(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        settings = config.load()
        settings.discover.interval_hours = 2
        config.save(settings)
        for n in range(20):
            add_topic(f"t{n}")
        clock.now = datetime(2026, 6, 2, 7, tzinfo=UTC)
        for _ in range(24):
            await tick(service)
            clock.now += HOUR
        assert fake.calls["search"] == 80
        assert not any(s.last_error for s in feed_store.list_sources())

    async def test_automatic_syncs_never_use_the_reserve(
        self, service: Discover, fake: FakeYouTube
    ) -> None:
        topic = add_topic()
        for _ in range(85):
            await sync(service, topic.id, manual=False)
        assert fake.calls["search"] == 80
        await sync(service, topic.id, manual=True)
        assert fake.calls["search"] == 81

    async def test_next_sync(self, service: Discover, clock: Clock) -> None:
        def next_sync() -> datetime | None:
            return service.next_sync_at(feed_store.list_sources(enabled_only=True))

        assert next_sync() == clock.now
        await tick(service)
        assert next_sync() == clock.now + 3 * HOUR
        feed_store.delete_source("popular")
        assert next_sync() is None


class TestQuotaIsUsedUp:
    async def test_the_source_is_due_when_the_new_day_starts(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        feed_store.delete_source("popular")
        topic = add_topic()
        fake.interfere = lambda *_: error(403, "quotaExceeded")
        clock.now = datetime(2026, 6, 2, 5, 30, tzinfo=UTC)  # 22:30 in California
        await tick(service)
        midnight = datetime(2026, 6, 2, 7, tzinfo=UTC)

        def state() -> tuple[str | None, datetime | None]:
            sources = feed_store.list_sources(enabled_only=True)
            return service.current_error(sources[0]), service.next_sync_at(sources)

        assert state() == ("quota_exceeded", midnight)
        clock.now = midnight - timedelta(seconds=1)
        await tick(service)
        assert fake.calls["search"] == 1

        clock.now = midnight
        assert state() == (None, midnight)
        fake.interfere = lambda *_: None
        await tick(service)
        assert titles(clock.now, source=topic.id)

    async def test_no_useless_attempts_during_the_day(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        feed_store.delete_source("popular")
        add_topic()
        fake.interfere = lambda *_: error(403, "quotaExceeded")
        clock.now = datetime(2026, 6, 2, 7, tzinfo=UTC)
        for _ in range(23):
            await tick(service)
            clock.now += HOUR
        assert fake.calls["search"] == 1


class TestOtherQuestion:
    """A list belongs to the question it answered."""

    async def test_another_topic_starts_empty(self, service: Discover, clock: Clock) -> None:
        topic = add_topic()
        await sync(service)
        topic.params = {"query": "something else"}
        topic.label = "New name"
        feed_store.update_source(topic)
        assert titles(clock.now, source=topic.id) == []
        assert titles(clock.now)
        changed = feed_store.get_source(topic.id)
        assert changed and (changed.last_synced_at, changed.last_attempt_at) == (None, None)

    async def test_another_name_keeps_the_list(self, service: Discover, clock: Clock) -> None:
        topic = add_topic()
        await sync(service)
        topic.label = "New name"
        feed_store.update_source(topic)
        assert titles(clock.now, source=topic.id)

    async def test_another_region_empties_what_follows_it(
        self, service: Discover, clock: Clock
    ) -> None:
        fixed = feed_store.add_source(FeedSource("popular", "", {"region": "US"}), START)
        channel = feed_store.add_source(
            FeedSource("channel", "x", {"channel_id": OWN_CHANNEL}), START
        )
        await sync(service)
        settings = config.load()
        settings.discover.region = "BE"
        config.save(settings)
        await service.region_changed()
        assert titles(clock.now, source="popular") == []
        assert titles(clock.now, source=fixed.id)
        assert titles(clock.now, source=channel.id)

    async def test_a_running_sync_cannot_bring_the_old_list_back(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        topic = add_topic()
        channel = feed_store.add_source(
            FeedSource("channel", "x", {"channel_id": OWN_CHANNEL}), START
        )
        searching = asyncio.Event()

        def interfere(method: str, params: httpx.QueryParams) -> None:
            if method == "search" and params["q"] == "AI":
                searching.set()

        fake.interfere = interfere
        service.request_sync([topic.id, channel.id], manual=True)
        await searching.wait()
        topic.params = {"query": "something else"}
        await service.change(feed_store.update_source, topic)
        await service.wait()
        assert titles(clock.now, source=topic.id) == []
        # The interrupted topic ran again with the new question, the finished channel did not.
        assert [r.url.params["q"] for r in fake.requests if r.url.path.endswith("search")] == [
            "AI",
            "something else",
        ]
        assert fake.calls["playlistItems"] == 1


class TestThirtyDays:
    async def test_expired_records_are_deleted_and_never_shown(
        self, service: Discover, clock: Clock
    ) -> None:
        await tick(service)
        first = feed_store.get_item(video_id("talk"), clock.now)
        assert first
        clock.now += 30 * DAY - timedelta(seconds=1)
        assert titles(clock.now)

        # Not shown from that second on, even before the clean-up has run.
        clock.now += timedelta(seconds=1)
        assert titles(clock.now) == []
        assert feed_store.get_item(video_id("talk"), clock.now) is None
        assert count("feed_videos") > 0
        feed_store.cleanup(clock.now)
        assert (count("feed_videos"), count("feed_items")) == (0, 0)

    async def test_no_record_ever_gets_older_than_thirty_days(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        feed_store.set_mark(video_id("talk"), "saved", clock.now)
        # Everything else drops out of the list.
        fake.channels[OWN_CHANNEL][1].append(fake.popular["NL"][0])
        fake.popular["NL"] = [video("newcomer", clock.now)]
        for _ in range(45):
            clock.now += DAY
            await tick(service)
            with db.connection() as conn:
                oldest = conn.execute("SELECT min(refreshed_at) FROM feed_videos").fetchone()[0]
            assert datetime.fromisoformat(oldest) > clock.now - 30 * DAY
        assert count("feed_videos") == 2
        assert titles(clock.now, view="saved") == [
            "Hoe bouw je een bedrijf met <b>AI</b> & weinig geld?"
        ]

    @pytest.mark.parametrize("deleted", [True, False])
    async def test_saved_videos_stay_without_any_source(
        self, service: Discover, fake: FakeYouTube, clock: Clock, deleted: bool
    ) -> None:
        await tick(service)
        feed_store.set_mark(video_id("talk"), "saved", clock.now)
        feed_store.hide_channel(MUSIC_CHANNEL, clock.now)
        if deleted:
            feed_store.delete_source("popular")
        else:
            source = feed_store.list_sources()[0]
            source.enabled = False
            feed_store.update_source(source)
        for _ in range(70):
            clock.now += DAY
            await tick(service)
            assert len(titles(clock.now, view="saved")) == 1
            assert feed_store.list_hidden_channels()[0].channel_title == "Muziekkanaal"
        # Only when they are about to expire.
        assert fake.calls["videos"] + fake.calls["channels"] <= 1 + 2 * 3

    async def test_deleted_videos_are_not_asked_for_all_the_time(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        feed_store.delete_source("popular")
        feed_store.set_mark("gonegonegon", "saved", clock.now)
        for _ in range(24 * 6):
            await tick(service)
            clock.now += timedelta(minutes=10)
        assert sum(fake.calls.values()) == 4

    async def test_marks_remain_and_saved_videos_come_back(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        feed_store.set_mark(video_id("talk"), "saved", clock.now)
        feed_store.set_mark(video_id("free"), "hidden", clock.now)
        feed_store.mark_seen([video_id("game")], clock.now)
        fake.channels[OWN_CHANNEL][1].extend(fake.popular["NL"][:5])
        fake.popular["NL"] = []
        # The app stays closed for ten weeks.
        clock.now += timedelta(weeks=10)
        feed_store.cleanup(clock.now)
        assert (count("feed_videos"), count("feed_marks")) == (0, 3)
        await tick(service)
        assert len(titles(clock.now, view="saved")) == 1
        assert titles(clock.now, view="hidden") == ["Open documentaire"]

    async def test_a_saved_video_that_no_longer_exists_is_deleted(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        feed_store.set_mark(video_id("talk"), "saved", clock.now)
        fake.popular.clear()
        clock.now += 21 * DAY
        await tick(service)
        assert titles(clock.now, view="saved") == []
        assert count("feed_marks") == 1

    async def test_channel_names_expire_too(
        self, service: Discover, fake: FakeYouTube, clock: Clock
    ) -> None:
        await tick(service)
        feed_store.hide_channel(MUSIC_CHANNEL, clock.now)
        channel = feed_store.add_source(
            FeedSource("channel", "Eigen kanaal", {"channel_id": OWN_CHANNEL}, enabled=False),
            clock.now,
        )
        clock.now += 31 * DAY
        feed_store.cleanup(clock.now)
        assert feed_store.list_hidden_channels()[0].channel_title is None
        expired = feed_store.get_source(channel.id)
        assert expired and expired.label == OWN_CHANNEL
        await tick(service)
        assert feed_store.list_hidden_channels()[0].channel_title == "Muziekkanaal"

    async def test_records_from_a_wrong_clock_do_not_stay_forever(
        self, service: Discover, clock: Clock
    ) -> None:
        clock.now = START + 700 * DAY
        await tick(service)
        clock.now = START
        assert titles(clock.now) == []
        feed_store.cleanup(clock.now)
        assert count("feed_videos") == 0


class TestDeleteAll:
    async def test_removes_everything_from_youtube(self, service: Discover, clock: Clock) -> None:
        add_topic()
        feed_store.add_source(
            FeedSource("channel", "Eigen kanaal", {"channel_id": OWN_CHANNEL}), START
        )
        await sync(service)
        feed_store.set_mark(video_id("talk"), "saved", clock.now)
        feed_store.hide_channel(MUSIC_CHANNEL, clock.now)
        used = feed_store.quota_used(planning.pacific_day(clock.now))
        await service.delete_all()
        for table in ("feed_videos", "feed_items", "feed_marks", "feed_hidden_channels"):
            assert count(table) == 0
        assert [s.kind for s in feed_store.list_sources()] == ["popular", "topic"]
        # Google still counts these calls, so the app does too.
        assert feed_store.quota_used(planning.pacific_day(clock.now)) == used
        await tick(service)
        assert count("feed_videos") == 0

    async def test_a_running_sync_writes_nothing_afterwards(
        self, service: Discover, fake: FakeYouTube
    ) -> None:
        started = asyncio.Event()
        fake.interfere = lambda *_: started.set()
        service.request_sync(["popular"], manual=True)
        await started.wait()
        await service.delete_all()
        await asyncio.sleep(0.05)
        assert not service.syncing
        assert count("feed_videos") == 0


def test_the_feed_keeps_itself_up_to_date_in_the_real_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server starts the job queue itself, later than the app. The feed must not wait for it."""
    started: list[bool] = []
    monkeypatch.setattr(app_module.feed_service, "start", lambda: started.append(True))
    with TestClient(app_module.create_app(Security("x" * 16), start_jobs=False)):
        assert started == [True]
