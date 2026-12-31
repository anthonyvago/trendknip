"""Keeps the feed up to date (SPECIFICATION.md, 6.3).

One sync at a time. Each source remembers when it was last tried, also between
two starts of the app. That single moment decides when it is due again, so a
computer that wakes up after a night does one round and not eight.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable, Iterable
from datetime import datetime, timedelta

import httpx

from .. import config
from ..db import feed_store, rights_store
from ..db.feed_store import FeedSource
from . import planning, youtube
from .planning import Budget, Clock
from .youtube import Category, Channel, YouTube, YouTubeError

log = logging.getLogger(__name__)

SECRET = "youtube_api_key"  # noqa: S105 - the name of the key, not the key
OUT_OF_QUOTA = "quota_exceeded"
TICK_S = 20
#: Topics show what was watched most among videos of the last week.
TOPIC_WINDOW = timedelta(days=7)
#: Without a connection nothing is charged, so try again much sooner.
OFFLINE_RETRY = timedelta(minutes=5)
#: A stored time further ahead than this comes from a clock that was wrong.
CLOCK_SLACK = timedelta(minutes=1)
#: Saved videos refreshed at a time, five calls at most.
REFRESH_LIMIT = 250
#: Videos that no longer exist are asked for every time, so not too often.
REFRESH_PAUSE = timedelta(hours=6)
#: For the lists of countries and categories.
LIST_CACHE = timedelta(days=1)


class Discover:
    def __init__(
        self, clock: Clock = planning.now_utc, http: Callable[[], httpx.AsyncClient] | None = None
    ) -> None:
        self._clock = clock
        self._http = http or (lambda: youtube.new_http_client())
        self._scheduler: asyncio.Task[None] | None = None
        self._sync: asyncio.Task[None] | None = None
        self._writing: asyncio.Future[None] | None = None
        #: Source ID -> asked for by the user.
        self._waiting: dict[str, bool] = {}
        #: The sources of the current round, and those that still need their turn.
        self._active: set[str] = set()
        self._unfinished: dict[str, bool] = {}
        #: No sync starts while this is held.
        self._changing = asyncio.Lock()
        self._kept_refreshed_at: datetime | None = None
        self._offline_since: datetime | None = None
        self._categories: dict[tuple[str, str], tuple[datetime, list[Category]]] = {}
        self._regions: tuple[datetime, list[str]] | None = None

    # -- life cycle --------------------------------------------------------

    def start(self) -> None:
        self._scheduler = asyncio.create_task(self._run_scheduler())

    async def stop(self) -> None:
        if self._scheduler:
            self._scheduler.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._scheduler
            self._scheduler = None
        await self._stop_sync()

    async def _stop_sync(self) -> None:
        self._waiting.clear()
        if self._sync and not self._sync.done():
            self._sync.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._sync
        self._sync = None
        if self._writing and not self._writing.done():
            # A thread cannot be cancelled; wait so nothing is written afterwards.
            await self._writing
        self._writing = None

    async def _run_scheduler(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("Updating the feed failed.")
            await asyncio.sleep(TICK_S)

    async def tick(self) -> None:
        """Delete what has expired and start a sync for the sources that are due."""
        await asyncio.to_thread(feed_store.cleanup, self._clock())
        await asyncio.to_thread(rights_store.follow_feed)
        if self.syncing or self._waiting_for_connection():
            return
        due = await asyncio.to_thread(self._due_sources)
        if not due and not await asyncio.to_thread(self._kept_is_due):
            return
        has_key = await asyncio.to_thread(config.get_secret, SECRET) is not None
        if has_key:
            self.request_sync(due, manual=False)
            self._start_sync()

    # -- planning ----------------------------------------------------------

    @property
    def syncing(self) -> bool:
        return self._sync is not None and not self._sync.done()

    def _waiting_for_connection(self) -> bool:
        if self._offline_since is None:
            return False
        return timedelta(0) <= self._clock() - self._offline_since < OFFLINE_RETRY

    @staticmethod
    def _interval(sources: Iterable[FeedSource]) -> timedelta:
        """The chosen interval, or a longer one when there are too many topics for it."""
        chosen = config.load().discover.interval_hours
        topics = sum(source.kind == "topic" for source in sources)
        return timedelta(hours=planning.fitting_interval(chosen, topics) or planning.INTERVALS[-1])

    @staticmethod
    def _next_attempt(source: FeedSource, interval: timedelta, now: datetime) -> datetime:
        if source.last_attempt_at is None:
            return now
        last = datetime.fromisoformat(source.last_attempt_at)
        if last > now + CLOCK_SLACK:
            return now
        # More attempts today are pointless, and at midnight there is new quota.
        return planning.resets_at(last) if source.last_error == OUT_OF_QUOTA else last + interval

    def _due_sources(self) -> list[str]:
        sources = feed_store.list_sources(enabled_only=True)
        interval, now = self._interval(sources), self._clock()
        return [s.id for s in sources if self._next_attempt(s, interval, now) <= now]

    def current_error(self, source: FeedSource) -> str | None:
        """The last error, unless it was about the quota of an earlier day."""
        if source.last_error == OUT_OF_QUOTA and source.last_attempt_at:
            last = datetime.fromisoformat(source.last_attempt_at)
            if planning.pacific_day(last) != planning.pacific_day(self._clock()):
                return None
        return source.last_error

    def _kept_is_due(self) -> bool:
        """Whether saved videos or hidden channels are about to expire. Needed next to
        the syncs of the sources, because the user can pause or delete all of those."""
        now, last = self._clock(), self._kept_refreshed_at
        if last and timedelta(0) <= now - last < REFRESH_PAUSE:
            return False
        return bool(
            feed_store.marks_to_refresh(now, 1) or feed_store.hidden_channels_to_refresh(now, 1)
        )

    def next_sync_at(self, sources: list[FeedSource]) -> datetime | None:
        """When the next enabled source is due."""
        if not sources:
            return None
        interval, now = self._interval(sources), self._clock()
        moment = max(min(self._next_attempt(s, interval, now) for s in sources), now)
        if self._offline_since and self._waiting_for_connection():
            return max(moment, self._offline_since + OFFLINE_RETRY)
        return moment

    # -- syncing -----------------------------------------------------------

    def request_sync(self, source_ids: Iterable[str], *, manual: bool) -> None:
        """Sync these sources now, or right after the sync that is running."""
        for source_id in source_ids:
            if source_id not in self._active:
                self._waiting[source_id] = manual or self._waiting.get(source_id, False)
        if self._waiting:
            self._start_sync()

    def _start_sync(self) -> None:
        if not self.syncing and not self._changing.locked():
            self._sync = asyncio.create_task(self._run_sync())

    async def change[**P, T](
        self, function: Callable[P, T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        """Change what sources ask for. A running sync still has the old question, so it
        stops first, and what it had not finished runs again afterwards."""
        unfinished: dict[str, bool] = {}
        try:
            async with self._changing:
                unfinished = self._unfinished | self._waiting
                await self._stop_sync()
                return await asyncio.to_thread(function, *args, **kwargs)
        finally:
            for source_id, manual in unfinished.items():
                self.request_sync([source_id], manual=manual)
            self.request_sync([], manual=False)  # what was asked for in the meantime

    async def wait(self) -> None:
        """Wait until no sync is running."""
        while self._sync and not self._sync.done():
            await asyncio.wait([self._sync])

    async def _run_sync(self) -> None:
        while True:
            round_, self._waiting = self._waiting, {}
            self._active, self._unfinished = set(round_), dict(round_)
            try:
                await self._sync_round(round_)
            except Exception:
                log.exception("A sync of the feed stopped.")
            finally:
                self._active, self._unfinished = set(), {}
            if not self._waiting:
                return

    async def _write[**P](
        self, function: Callable[P, None], *args: P.args, **kwargs: P.kwargs
    ) -> None:
        self._writing = asyncio.ensure_future(asyncio.to_thread(function, *args, **kwargs))
        await asyncio.shield(self._writing)

    async def _sync_round(self, round_: dict[str, bool]) -> None:
        key = await asyncio.to_thread(config.get_secret, SECRET)
        if not key:
            return
        settings = await asyncio.to_thread(config.load)
        sources = [
            source
            for source in await asyncio.to_thread(feed_store.list_sources, enabled_only=True)
            if source.id in round_
        ]
        # Topics last, the one that waited longest first: they share a small quota.
        sources.sort(key=lambda s: (s.kind == "topic", s.last_attempt_at or ""))
        stopped: YouTubeError | None = None
        searches_left = True

        async with self._http() as http:
            for source in sources:
                error = stopped
                if source.kind == "topic" and not searches_left:
                    error = YouTubeError(OUT_OF_QUOTA, "search")
                if error is None:
                    error = await self._sync_source(http, key, source, settings, round_[source.id])
                if error is None:
                    self._offline_since = None
                    self._unfinished.pop(source.id, None)
                    continue
                await self._write(
                    feed_store.source_failed,
                    source.id,
                    error.code,
                    # Offline sources stay due.
                    None if error.code == "offline" else self._clock(),
                )
                self._unfinished.pop(source.id, None)
                if error.code == "offline":
                    self._offline_since = self._clock()
                if error.code == OUT_OF_QUOTA and error.bucket == "search":
                    searches_left = False
                elif error.code == OUT_OF_QUOTA or error.code in youtube.FATAL:
                    stopped = error
            if stopped is None and await asyncio.to_thread(self._kept_is_due):
                await self._refresh_kept(YouTube(http, key, Budget(False, self._clock)))

    async def _sync_source(
        self,
        http: httpx.AsyncClient,
        key: str,
        source: FeedSource,
        settings: config.Settings,
        manual: bool,
    ) -> YouTubeError | None:
        """Sync one source. A failure is returned, so the others still get their turn."""
        try:
            client = YouTube(http, key, Budget(manual, self._clock))
            region = source.params.get("region") or settings.discover.region
            label = None
            if source.kind == "popular":
                videos = await client.popular(region, source.params.get("category_id"))
                ids = [video.video_id for video in videos]
            else:
                if source.kind == "topic":
                    ids = await client.search(
                        source.params["query"],
                        region,
                        settings.general.language,
                        self._clock() - TOPIC_WINDOW,
                    )
                else:
                    channel = await client.find_channel({"id": source.params["channel_id"]})
                    label = channel.title
                    ids = await client.uploads(channel.uploads) if channel.uploads else []
                videos = await client.videos(ids)
            await self._write(
                feed_store.save_list, source.id, ids, videos, self._clock(), label=label
            )
        except YouTubeError as exc:
            return exc
        except Exception:
            log.exception("A source of the feed could not be read.")
            return YouTubeError("youtube_error")
        return None

    async def _refresh_kept(self, client: YouTube) -> None:
        """Refresh saved videos and hidden channels before their 30 days are over."""
        now = self._kept_refreshed_at = self._clock()
        try:
            ids = await asyncio.to_thread(feed_store.marks_to_refresh, now, REFRESH_LIMIT)
            if ids:
                videos = await client.videos(ids)
                gone = set(ids) - {video.video_id for video in videos}
                await self._write(feed_store.save_videos, videos, gone, now)
            channel_ids = await asyncio.to_thread(
                feed_store.hidden_channels_to_refresh, now, youtube.PAGE_SIZE
            )
            if channel_ids:
                channels = await client.channels({"id": ",".join(channel_ids)})
                await self._write(
                    feed_store.save_channel_titles, {c.channel_id: c.title for c in channels}, now
                )
        except YouTubeError as exc:
            log.warning("Refreshing saved videos failed: %s", exc.code)
            if exc.code == "offline":
                self._offline_since = now
                self._kept_refreshed_at = None

    # -- questions from the interface --------------------------------------

    @contextlib.asynccontextmanager
    async def _client(self) -> AsyncIterator[YouTube]:
        key = await asyncio.to_thread(config.get_secret, SECRET)
        if not key:
            raise YouTubeError("key_missing")
        async with self._http() as http:
            yield YouTube(http, key, Budget(True, self._clock))

    async def test_key(self) -> str:
        """``ok``, or the code of what is wrong. Costs one unit."""
        try:
            async with self._client() as client:
                await client.categories(config.load().discover.region, "en")
        except YouTubeError as exc:
            return exc.code
        return "ok"

    async def find_channel(self, reference: str) -> Channel:
        """Look up a channel by ID, @handle, or address."""
        criteria = youtube.parse_channel_reference(reference)
        if criteria is None:
            raise YouTubeError("channel_not_found")
        async with self._client() as client:
            return await client.find_channel(criteria)

    def _still_valid(self, stored_at: datetime) -> bool:
        return timedelta(0) <= self._clock() - stored_at < LIST_CACHE

    async def categories(self, region: str, language: str) -> list[Category]:
        cached = self._categories.get((region, language))
        if cached and self._still_valid(cached[0]):
            return cached[1]
        async with self._client() as client:
            categories = await client.categories(region, language)
        self._categories[region, language] = (self._clock(), categories)
        return categories

    async def regions(self) -> list[str]:
        if self._regions and self._still_valid(self._regions[0]):
            return self._regions[1]
        async with self._client() as client:
            regions = await client.regions()
        self._regions = (self._clock(), regions)
        return regions

    async def region_changed(self) -> None:
        """Call this after saving another region in the settings."""
        await self.change(feed_store.region_changed)

    async def delete_all(self) -> None:
        """Remove everything that came from YouTube, also from a sync that is running."""
        self._categories.clear()
        self._regions = None
        async with self._changing:
            await self._stop_sync()
            await asyncio.to_thread(feed_store.delete_all, self._clock())
            await asyncio.to_thread(rights_store.follow_feed)


feed_service = Discover()
