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

from trendknip import config, db, paths
from trendknip.db import feed_store
from trendknip.discover import youtube

PAGE = 50
OWN_CHANNEL = "UCownchannel000000000000"
MUSIC_CHANNEL = "UCmusicchannel0000000000"
HANDLES = {"@eigenkanaal": OWN_CHANNEL, "@muziek": MUSIC_CHANNEL}
REGIONS = ("NL", "BE", "DE", "US", "SR")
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
    handles: dict[str, str] = field(default_factory=lambda: dict(HANDLES))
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
            "i18nRegions": self._answer_regions,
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
            ids = [self.handles.get("@" + params["forHandle"].removeprefix("@").lower(), "")]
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

    def _answer_regions(self, params: httpx.QueryParams) -> httpx.Response:
        assert params["part"] == "snippet"
        items = [{"id": code, "snippet": {"gl": code, "name": "Name"}} for code in REGIONS]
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


# --------------------------------------------------------------------------
# The interface tests (frontend/e2e)
# --------------------------------------------------------------------------

E2E_KEY = "AIza-interface-tests"
#: Videos that every later sync of the popular list adds at the end of the list.
E2E_NEW = 12

_Entry = tuple[str, str, dict[str, Any]]
_CHANNELS = {
    "Groen Dichtbij": "UCgroendichtbij000000000",
    "Waterwerken": "UCwaterwerken00000000000",
    "De Werkplaats": "UCdewerkplaats0000000000",
    "Verhalen aan Zee": "UCverhalenaanzee00000000",
    "Harbour Stories": "UCharbourstories00000000",
    "Bakkerij Noord": "UCbakkerijnoord000000000",
}
_POPULAR: list[_Entry] = [
    ("Zo bouw je een moestuin op een balkon van twee vierkante meter", "Groen Dichtbij",
     {"duration": "PT18M42S", "views": 1_234_567}),
    ("De Afsluitdijk van binnen: kijkje in de nieuwe sluizen", "Waterwerken",
     {"duration": "PT1H4M10S", "license": "creativeCommon", "views": 48_208}),
    ("How lighthouses still guide ships at night", "Harbour Stories",
     {"duration": "PT40M10S", "language": "en-GB", "views": 193_042}),
    ("Nu live: storm op de Noordzee", "Verhalen aan Zee", {"duration": "P0D", "live": "live"}),
    ("Interview met een vuurtorenwachter", "Verhalen aan Zee",
     {"duration": "PT12M34S", "license": "creativeCommon", "views": 1}),
    ("Eén tip voor knapperig brood", "Bakkerij Noord", {"duration": "PT45S"}),
    ("Brood bakken met zuurdesem, stap voor stap uitgelegd voor beginners thuis",
     "Bakkerij Noord", {"duration": "PT32M7S", "views": 88_410}),
    ("Een speelfilm uit 1931 & <b>hoe</b> die is hersteld", "Harbour Stories",
     {"duration": "PT1H47M", "category": "1", "language": None, "views": None}),
]  # fmt: skip
_TOPICS: dict[str, list[_Entry]] = {
    "moestuin": [
        ("Tomaten kweken in potten", "Groen Dichtbij",
         {"duration": "PT21M5S", "license": "creativeCommon"}),
        ("Compost maken zonder stank", "Groen Dichtbij", {"duration": "PT9M50S"}),
        ("Growing vegetables in a tiny garden", "Harbour Stories",
         {"duration": "PT27M", "language": "en"}),
    ],
    "zelf ondernemen": [
        ("Ondernemen zonder personeel, kan dat nog in 2026?", "De Werkplaats",
         {"duration": "PT32M7S"}),
        ("Zo reken je een eerlijk uurtarief uit", "De Werkplaats", {"duration": "PT14M20S"}),
    ],
}  # fmt: skip


def interface_tests(now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> FakeYouTube:
    """A believable feed of more than two pages, which grows with every later sync."""

    def make(entry: _Entry, part: int, age_hours: float) -> dict[str, Any]:
        title, channel, details = entry
        return video(
            f"{title} {part}",
            now() - timedelta(hours=age_hours),
            title=title if part == 1 else f"{title} (deel {part})",
            channel=_CHANNELS[channel],
            channel_title=channel,
            **({"category": "10"} | details),
        )

    def series(entries: list[_Entry], parts: int) -> list[dict[str, Any]]:
        return [
            make(entry, part, 5 + 3 * (len(entries) * (part - 1) + place))
            for part in range(1, parts + 1)
            for place, entry in enumerate(entries)
        ]

    popular = series(_POPULAR, 7)
    # Long enough that the app asks before it downloads.
    popular[-1]["contentDetails"]["duration"] = "PT4H12M"
    topics = {query: series(entries, 5) for query, entries in _TOPICS.items()}
    # The same titles in another country are still other videos.
    abroad = [make(entry, 30, 8 + place) for place, entry in enumerate(_POPULAR)]
    everything = [*popular, *(item for items in topics.values() for item in items)]
    fake = FakeYouTube(
        now=now,
        popular={"NL": popular, "BE": abroad, "DE": abroad, "US": abroad, "SR": abroad},
        topics=topics,
        channels={
            channel: (name, [i for i in everything if i["snippet"]["channelId"] == channel])
            for name, channel in _CHANNELS.items()
        },
        handles={
            f"@{name.replace(' ', '').lower()}": channel for name, channel in _CHANNELS.items()
        },
    )

    rounds = 0

    def grow(method: str, params: httpx.QueryParams) -> None:
        nonlocal rounds
        if method != "videos" or params.get("regionCode") != "NL" or "pageToken" in params:
            return
        rounds += 1
        if rounds > 1:
            popular.extend(make(_POPULAR[0], 100 * rounds + n, 1) for n in range(E2E_NEW))

    fake.interfere = grow
    return fake


def install() -> None:
    """Replace YouTube for a whole process (tests/e2e_server.py), with a key and two topics."""
    fake = interface_tests()
    youtube.new_http_client = fake.client
    config.set_secret("youtube_api_key", E2E_KEY)
    paths.ensure_layout()
    db.init()
    for label, query in (("Moestuin", "moestuin"), ("Ondernemen", "zelf ondernemen")):
        source = feed_store.FeedSource("topic", label, {"query": query})
        feed_store.add_source(source, datetime.now(UTC))
