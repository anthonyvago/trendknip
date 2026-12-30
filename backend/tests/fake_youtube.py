"""A stand-in for the YouTube Data API v3, for tests and the interface tests.

Answers in the shape of the real API (checked on 30 December 2026 against the
reference and, for errors, against real answers). It charges and refuses the way
Google does, and it is strict: a call the real API would refuse fails here too.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from trendknip.discover import youtube

PAGE = 50
OWN_CHANNEL = "UCownchannel000000000000"
MUSIC_CHANNEL = "UCmusicchannel0000000000"
HANDLES = {"@eigenkanaal": OWN_CHANNEL, "@muziek": MUSIC_CHANNEL}
CATEGORIES = {"1": "Film & Animation", "10": "Music", "20": "Gaming", "18": "Short Movies"}


def video_id(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:11]


def video(
    seed: str,
    published: datetime,
    *,
    title: str = "",
    channel: str = MUSIC_CHANNEL,
    channel_title: str = "Muziekkanaal",
    category: str = "10",
    duration: str = "PT12M30S",
    license: str = "youtube",
    live: str = "none",
    language: str | None = "nl",
    views: int | None = 1000,
) -> dict[str, Any]:
    """One item as `videos.list` returns it, extra fields included."""
    identifier = video_id(seed)
    snippet = {
        "publishedAt": published.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "channelId": channel,
        "title": title or seed,
        "description": "Not used by the app",
        "thumbnails": {
            size: {"url": f"https://i.ytimg.com/vi/{identifier}/{name}.jpg", "width": 1}
            for size, name in (("default", "default"), ("medium", "mqdefault"))
        },
        "channelTitle": channel_title,
        "categoryId": category,
        "liveBroadcastContent": live,
    }
    if language:
        snippet["defaultAudioLanguage"] = language
    return {
        "kind": "youtube#video",
        "etag": "etag",
        "id": identifier,
        "snippet": snippet,
        "contentDetails": {"duration": duration, "dimension": "2d"} if duration else {},
        "status": {"license": license, "embeddable": True},
        "statistics": {} if views is None else {"viewCount": str(views)},
    }


def error(status: int, reason: str, detail: str | None = None) -> httpx.Response:
    """An error in the shape of Google: an old reason and sometimes a new detail."""
    body: dict[str, Any] = {
        "code": status,
        "message": "For developers.",
        "errors": [{"message": "For developers.", "domain": "global", "reason": reason}],
    }
    if detail:
        body["details"] = [
            {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": detail},
            {"@type": "type.googleapis.com/google.rpc.LocalizedMessage", "locale": "en-US"},
        ]
    return httpx.Response(status, json={"error": body})


@dataclass
class FakeYouTube:
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    #: Region -> video items in the order of the chart.
    popular: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    #: Search term -> video items by views.
    topics: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    #: Channel ID -> title and uploads, newest first.
    channels: dict[str, tuple[str, list[dict[str, Any]]]] = field(default_factory=dict)
    #: Called first. Return or raise something to break a call.
    interfere: Callable[[str, httpx.QueryParams], httpx.Response | None] = lambda *_: None
    calls: Counter[str] = field(default_factory=Counter)
    requests: list[httpx.Request] = field(default_factory=list)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self._answer))

    def _videos(self) -> dict[str, dict[str, Any]]:
        lists = [
            *self.popular.values(),
            *self.topics.values(),
            *(uploads for _, uploads in self.channels.values()),
        ]
        return {item["id"]: item for items in lists for item in items if "id" in item}

    def _answer(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.removeprefix("/youtube/v3/")
        params = request.url.params
        self.calls[method] += 1
        self.requests.append(request)
        if not request.headers.get("X-Goog-Api-Key", "").startswith("AIza"):
            return error(400, "badRequest", "API_KEY_INVALID")
        if (answer := self.interfere(method, params)) is not None:
            return answer
        assert int(params.get("maxResults", 5)) <= PAGE
        answers: dict[str, Callable[[httpx.QueryParams], httpx.Response]] = {
            "videos": self._answer_videos,
            "search": self._answer_search,
            "channels": self._answer_channels,
            "playlistItems": self._answer_uploads,
            "videoCategories": self._answer_categories,
        }
        return answers[method](params)

    @staticmethod
    def _page(items: list[Any], params: httpx.QueryParams) -> httpx.Response:
        start = int(params.get("pageToken", 0))
        end = start + int(params.get("maxResults", 5))
        body: dict[str, Any] = {"kind": "youtube#listResponse", "items": items[start:end]}
        if end < len(items):
            body["nextPageToken"] = str(end)
        return httpx.Response(200, json=body)

    def _answer_videos(self, params: httpx.QueryParams) -> httpx.Response:
        assert ("id" in params) != ("chart" in params)
        if "id" in params:
            ids = params["id"].split(",")
            assert len(ids) <= PAGE
            known = self._videos()
            return httpx.Response(200, json={"items": [known[i] for i in ids if i in known]})
        assert params["chart"] == "mostPopular"
        items = self.popular.get(params["regionCode"], [])
        if category := params.get("videoCategoryId"):
            items = [i for i in items if i["snippet"]["categoryId"] == category]
            if not items:
                return error(400, "videoChartNotFound")
        return self._page(items, params)

    def _answer_search(self, params: httpx.QueryParams) -> httpx.Response:
        assert (params["type"], params["order"]) == ("video", "viewCount")
        after = datetime.fromisoformat(params["publishedAfter"])
        assert after < self.now()
        items = [
            {"kind": "youtube#searchResult", "id": {"kind": "youtube#video", "videoId": i["id"]}}
            for i in self.topics.get(params["q"], [])
            if datetime.fromisoformat(i["snippet"]["publishedAt"]) >= after
        ]
        return self._page(items, params)

    def _answer_channels(self, params: httpx.QueryParams) -> httpx.Response:
        if "forHandle" in params:
            ids = [HANDLES.get("@" + params["forHandle"].removeprefix("@").lower(), "")]
        else:
            ids = params.get("id", "").split(",")
        items = [
            {
                "kind": "youtube#channel",
                "id": channel,
                "snippet": {"title": self.channels[channel][0]},
                "contentDetails": {"relatedPlaylists": {"likes": "", "uploads": "UU" + channel}},
            }
            for channel in ids
            if channel in self.channels
        ]
        # The real API leaves `items` out when nothing was found.
        return httpx.Response(200, json={"items": items} if items else {"pageInfo": {}})

    def _answer_uploads(self, params: httpx.QueryParams) -> httpx.Response:
        _, uploads = self.channels[params["playlistId"].removeprefix("UU")]
        if not uploads:
            return error(404, "playlistNotFound")
        return self._page([{"contentDetails": {"videoId": i["id"]}} for i in uploads], params)

    def _answer_categories(self, params: httpx.QueryParams) -> httpx.Response:
        items = [
            {"id": key, "snippet": {"title": title, "assignable": key != "18"}}
            for key, title in CATEGORIES.items()
        ]
        return httpx.Response(200, json={"items": items})


def example(now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> FakeYouTube:
    """A small but varied YouTube, the same on every run apart from the dates."""

    def ago(**parts: float) -> datetime:
        return now() - timedelta(**parts)

    music = [
        video(f"music {n}", ago(days=n % 9, hours=2), title=f"Nieuwe single {n}", views=90_000 // n)
        for n in range(1, 41)
    ]
    popular = [
        video(
            "talk",
            ago(hours=5),
            title="Hoe bouw je een bedrijf met <b>AI</b> & weinig geld?",
            channel=OWN_CHANNEL,
            channel_title="Eigen kanaal",
            category="1",
            duration="PT1H2M3S",
            views=1_234_567,
        ),
        video("short", ago(hours=6), title="Korte clip", duration="PT45S"),
        video("live", ago(hours=1), title="Nu live", duration="P0D", live="live"),
        video("planned", ago(hours=1), title="Straks live", duration="", live="upcoming"),
        video(
            "free",
            ago(days=2),
            title="Open documentaire",
            category="1",
            license="creativeCommon",
            language="en-GB",
        ),
        video("game", ago(days=3), title="Speedrun", category="20", language=None, views=None),
        *music,
    ]
    topic = [video(f"ai {n}", ago(days=1, hours=n), title=f"AI-nieuws {n}") for n in range(1, 13)]
    uploads = [
        video(
            f"own {n}",
            ago(days=n),
            title=f"Aflevering {n}",
            channel=OWN_CHANNEL,
            channel_title="Eigen kanaal",
        )
        for n in range(1, 6)
    ]
    return FakeYouTube(
        now=now,
        popular={"NL": popular, "US": list(reversed(popular))},
        topics={"AI": topic},
        channels={OWN_CHANNEL: ("Eigen kanaal", uploads), MUSIC_CHANNEL: ("Muziekkanaal", [])},
    )


def install() -> None:
    """Replace YouTube for a whole process (tests/e2e_server.py)."""
    fake = example()
    youtube.new_http_client = fake.client
