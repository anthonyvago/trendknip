"""A small client for the YouTube Data API v3.

Answers are untrusted: fields are checked one by one, unknown fields are ignored,
and an item that is not complete is skipped. The key travels in a header, so it
never becomes part of an address or a log line.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import batched
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx

from ..config import DEFAULT_ADDRESSES
from ..db.feed_store import Bucket, VideoDetails, stamp
from ..pipeline.captions import clean_text
from .planning import Budget

log = logging.getLogger(__name__)

BASE_URL = DEFAULT_ADDRESSES["youtube_api_key"]
PAGE_SIZE = 50
#: The popular list ends at about 200 videos. It stops earlier when there are fewer.
POPULAR_PAGES = 4
TIMEOUT = httpx.Timeout(20, connect=10)

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}")
REGION = re.compile(r"[A-Z]{2}")
_HANDLE = re.compile(r"@?[\w.·-]{3,30}")
_LANGUAGE = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]+)*")
_DURATION = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")
#: The security policy of the interface allows images from this host only.
_THUMBNAIL_HOST = "https://i.ytimg.com/"

_NOT_ENABLED = {"accessNotConfigured", "SERVICE_DISABLED", "API_KEY_SERVICE_BLOCKED"}
_BAD_KEY = {
    "keyInvalid",
    "API_KEY_INVALID",
    "API_KEY_HTTP_REFERRER_BLOCKED",
    "API_KEY_IP_ADDRESS_BLOCKED",
    "API_KEY_ANDROID_APP_BLOCKED",
    "API_KEY_IOS_APP_BLOCKED",
    "ACCESS_DENIED",
    "CONSUMER_INVALID",
    "CONSUMER_SUSPENDED",
}
_OUT_OF_QUOTA = {
    "quotaExceeded",
    "dailyLimitExceeded",
    "rateLimitExceeded",
    "RATE_LIMIT_EXCEEDED",
    "RESOURCE_QUOTA_EXCEEDED",
}

#: Errors that every following call would get as well.
FATAL = {"offline", "key_invalid", "api_not_enabled"}


class YouTubeError(Exception):
    """A call failed. ``code`` is one the interface can explain (docs/API.md)."""

    def __init__(self, code: str, bucket: Bucket = "general") -> None:
        super().__init__(code)
        self.code = code
        self.bucket = bucket


@dataclass(frozen=True)
class Channel:
    channel_id: str
    title: str
    uploads: str | None


@dataclass(frozen=True)
class Category:
    id: str
    title: str


def new_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT)


def _reasons(body: Any) -> set[str]:
    try:
        error = body["error"]
        return {
            str(entry.get("reason"))
            for entry in [*error.get("errors", []), *error.get("details", [])]
        }
    except (AttributeError, KeyError, TypeError):
        return set()


def _error_code(status: int, body: Any) -> str:
    reasons = _reasons(body)
    if reasons & _NOT_ENABLED:
        return "api_not_enabled"
    if reasons & _BAD_KEY or status == 401:
        return "key_invalid"
    if reasons & _OUT_OF_QUOTA or status == 429:
        return "quota_exceeded"
    if "videoChartNotFound" in reasons:
        return "chart_not_found"
    if "playlistNotFound" in reasons:
        return "playlist_not_found"
    return "youtube_error"


def _parse_duration(value: Any) -> int:
    """Seconds. Upcoming and live broadcasts have no duration, or ``P0D``."""
    match = _DURATION.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return 0
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def _thumbnail(thumbnails: Any) -> str:
    # `medium` is the smallest one without black bars.
    for size in ("medium", "high", "default"):
        url = (thumbnails or {}).get(size, {}).get("url", "")
        if isinstance(url, str) and url.startswith(_THUMBNAIL_HOST):
            return url
    return ""


def _text(value: Any) -> str:
    text = clean_text(value) if isinstance(value, str) else ""
    if not text:
        raise ValueError("text is missing")
    return text


def _matching(pattern: re.Pattern[str], value: Any) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError("unexpected identifier")
    return value


def parse_video(item: Any) -> VideoDetails:
    snippet = item["snippet"]
    language = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage")
    live = snippet.get("liveBroadcastContent")
    views = (item.get("statistics") or {}).get("viewCount")
    category = snippet.get("categoryId")
    return VideoDetails(
        video_id=_matching(VIDEO_ID, item["id"]),
        title=_text(snippet["title"]),
        channel_id=_matching(CHANNEL_ID, snippet["channelId"]),
        channel_title=_text(snippet["channelTitle"]),
        category_id=str(category) if category else None,
        thumbnail_url=_thumbnail(snippet.get("thumbnails")),
        published_at=stamp(datetime.fromisoformat(snippet["publishedAt"])),
        duration_s=_parse_duration((item.get("contentDetails") or {}).get("duration")),
        view_count=int(views) if views is not None else None,
        license=(
            "creativeCommon"
            if (item.get("status") or {}).get("license") == "creativeCommon"
            else "youtube"
        ),
        live_state=live if live in ("live", "upcoming") else "none",
        language=(
            language if isinstance(language, str) and _LANGUAGE.fullmatch(language) else None
        ),
    )


def _parse_channel(item: Any) -> Channel:
    details = item.get("contentDetails") or {}
    uploads = (details.get("relatedPlaylists") or {}).get("uploads")
    return Channel(
        channel_id=_matching(CHANNEL_ID, item["id"]),
        title=_text(item["snippet"]["title"]),
        uploads=uploads if isinstance(uploads, str) and uploads else None,
    )


def _parse_category(item: Any) -> Category | None:
    if not item["snippet"].get("assignable"):
        return None
    return Category(id=_text(item["id"]), title=_text(item["snippet"]["title"]))


def _parse_all[T](items: Iterable[Any], parse: Any) -> Iterator[T]:
    for item in items:
        try:
            parsed = parse(item)
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            log.warning("Skipped an incomplete item from YouTube (%s).", type(exc).__name__)
            continue
        if parsed is not None:
            yield parsed


def parse_channel_reference(text: str) -> dict[str, str] | None:
    """Turn a channel ID, @handle, or address into a filter for ``channels.list``.

    Old custom addresses (``/c/name``) are not in the API and give None.
    """
    text = unquote(text.strip())
    if "/" in text:
        try:
            parts = urlsplit(text if "://" in text else f"https://{text}")
        except ValueError:
            return None
        if (parts.hostname or "").removeprefix("www.").removeprefix("m.") != "youtube.com":
            return None
        segments = [segment for segment in parts.path.split("/") if segment]
        if not segments:
            return None
        if segments[0] == "user" and len(segments) > 1:
            return {"forUsername": segments[1]}
        if segments[0] == "channel" and len(segments) > 1:
            return {"id": segments[1]} if CHANNEL_ID.fullmatch(segments[1]) else None
        if not segments[0].startswith("@"):
            return None
        text = segments[0]
    if CHANNEL_ID.fullmatch(text):
        return {"id": text}
    return {"forHandle": text} if _HANDLE.fullmatch(text) else None


class YouTube:
    """The calls the feed needs. Every call counts in ``budget`` first."""

    def __init__(self, http: httpx.AsyncClient, key: str, budget: Budget) -> None:
        if not (key.isascii() and key.isprintable()):
            raise YouTubeError("key_invalid")  # cannot be sent as a header
        self._http = http
        self._key = key
        self._budget = budget

    async def _get(
        self, path: str, params: dict[str, str | int], bucket: Bucket = "general"
    ) -> dict[str, Any]:
        # Before the call: Google also charges for requests that fail.
        day = await asyncio.to_thread(self._budget.take, bucket)
        if day is None:
            raise YouTubeError("quota_exceeded", bucket)
        try:
            response = await self._http.get(
                f"{BASE_URL}/{path}", params=params, headers={"X-Goog-Api-Key": self._key}
            )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            # Nothing reached Google, so nothing was charged.
            await asyncio.to_thread(self._budget.give_back, bucket, day)
            raise YouTubeError("offline", bucket) from exc
        except httpx.HTTPError as exc:
            raise YouTubeError("offline", bucket) from exc

        try:
            body = response.json()
        except ValueError:
            body = None
        if not response.is_success:
            code = _error_code(response.status_code, body)
            log.warning("YouTube answered %s to %s: %s", response.status_code, path, code)
            raise YouTubeError(code, bucket)
        if not isinstance(body, dict) or not isinstance(body.get("items", []), list):
            raise YouTubeError("youtube_error", bucket)
        return body

    async def popular(self, region: str, category_id: str | None) -> list[VideoDetails]:
        params: dict[str, str | int] = {
            "part": "snippet,contentDetails,statistics,status",
            "chart": "mostPopular",
            "regionCode": region,
            "maxResults": PAGE_SIZE,
        }
        if category_id:
            params["videoCategoryId"] = category_id
        videos: list[VideoDetails] = []
        for _ in range(POPULAR_PAGES):
            body = await self._get("videos", params)
            videos += _parse_all(body.get("items", []), parse_video)
            token = body.get("nextPageToken")
            if not isinstance(token, str) or not token:
                break
            params["pageToken"] = token
        return videos

    async def search(
        self, query: str, region: str, language: str | None, published_after: datetime
    ) -> list[str]:
        """IDs of the most viewed recent videos about a topic."""
        params: dict[str, str | int] = {
            "part": "snippet",
            "type": "video",
            "q": query,
            "order": "viewCount",
            "publishedAfter": published_after.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "regionCode": region,
            "maxResults": PAGE_SIZE,
        }
        if language:
            params["relevanceLanguage"] = language
        body = await self._get("search", params, "search")
        return list(
            _parse_all(body.get("items", []), lambda i: _matching(VIDEO_ID, i["id"]["videoId"]))
        )

    async def videos(self, video_ids: Iterable[str]) -> list[VideoDetails]:
        """Details. Videos that are private or removed are left out by YouTube."""
        found: list[VideoDetails] = []
        for batch in batched(video_ids, PAGE_SIZE):
            body = await self._get(
                "videos",
                {"part": "snippet,contentDetails,statistics,status", "id": ",".join(batch)},
            )
            found += _parse_all(body.get("items", []), parse_video)
        return found

    async def channels(self, criteria: dict[str, str]) -> list[Channel]:
        body = await self._get(
            "channels",
            {"part": "snippet,contentDetails", "maxResults": PAGE_SIZE, **criteria},
        )
        return list(_parse_all(body.get("items", []), _parse_channel))

    async def find_channel(self, criteria: dict[str, str]) -> Channel:
        channels = await self.channels(criteria)
        if not channels:
            raise YouTubeError("channel_not_found")
        return channels[0]

    async def uploads(self, playlist_id: str) -> list[str]:
        """IDs of the latest videos of a channel, newest first."""
        try:
            body = await self._get(
                "playlistItems",
                {"part": "contentDetails", "playlistId": playlist_id, "maxResults": PAGE_SIZE},
            )
        except YouTubeError as exc:
            if exc.code == "playlist_not_found":  # a channel without videos
                return []
            raise
        return list(
            _parse_all(
                body.get("items", []),
                lambda i: _matching(VIDEO_ID, i["contentDetails"]["videoId"]),
            )
        )

    async def categories(self, region: str, language: str) -> list[Category]:
        body = await self._get(
            "videoCategories", {"part": "snippet", "regionCode": region, "hl": language}
        )
        return list(_parse_all(body.get("items", []), _parse_category))

    async def regions(self) -> list[str]:
        """Codes of the countries that have their own YouTube."""
        body = await self._get("i18nRegions", {"part": "snippet"})
        return list(_parse_all(body.get("items", []), lambda i: _matching(REGION, i["id"])))
