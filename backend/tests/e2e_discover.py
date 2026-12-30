"""Discover for the interface tests: the contract from docs/API.md with made-up videos.

Kept in memory. ``POST /discover/sync`` finds a dozen new videos every time.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from trendknip import config
from trendknip.api import api_router
from trendknip.api.errors import api_error

SYNC_S = 1.0
MAX_TOPICS = {2: 6, 3: 10, 4: 13, 6: 20}
TOPICS = [
    ("Zo bouw je een moestuin op een balkon van twee vierkante meter", "Groen Dichtbij"),
    ("De Afsluitdijk van binnen: kijkje in de nieuwe sluizen", "Waterwerken"),
    ("Ondernemen zonder personeel, kan dat nog in 2026?", "De Werkplaats"),
    ("Interview met een vuurtorenwachter", "Verhalen aan Zee"),
    ("How lighthouses still guide ships at night", "Harbour Stories"),
    ("Brood bakken met zuurdesem, stap voor stap uitgelegd voor beginners thuis", "Bakkerij Noord"),
    ("Een week met de trein door Europa voor 200 euro", "Onderweg"),
    ("Hoe AI het nieuws verandert: gesprek met drie redacties", "Mediadenkers"),
]
DURATIONS = [1122, 3850, 1927, 754, 2410, 615, 4275, 1533]

router = APIRouter()
videos: dict[str, dict[str, Any]] = {}
first_seen: dict[str, datetime] = {}
video_source: dict[str, str] = {}
sources: dict[str, dict[str, Any]] = {}
hidden_channels: dict[str, str] = {}
sync = {"started": 0.0, "finished": datetime.now(UTC), "searches": 34}


def _add_videos(count: int, seen_at: datetime) -> None:
    source_ids = list(sources)
    for _ in range(count):
        n = len(videos)
        title, channel = TOPICS[n % len(TOPICS)]
        video_id = f"fake{n:07d}"
        videos[video_id] = {
            "video_id": video_id,
            "title": title if n < len(TOPICS) else f"{title} (deel {n // len(TOPICS) + 1})",
            "channel_id": f"UC{n % len(TOPICS):022d}",
            "channel_title": channel,
            "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
            "published_at": (datetime.now(UTC) - timedelta(hours=5 + n * 7)).isoformat(),
            "duration_s": DURATIONS[n % len(DURATIONS)],
            "view_count": 48_200 * (n % 9) + 7 * n + 1,
            "license": "creativeCommon" if n % 4 == 1 else "youtube",
            "live_state": "none",
            "language": "en" if "How" in title else "nl",
            "is_new": True,
            "mark": None,
            "url": f"https://www.youtube.com/watch?v={video_id}",
        }
        first_seen[video_id] = seen_at
        video_source[video_id] = source_ids[n % len(source_ids)]


def _add_source(kind: str, label: str, params: dict[str, str]) -> dict[str, Any]:
    source = {
        "id": uuid.uuid4().hex,
        "kind": kind,
        "label": label,
        "enabled": True,
        "params": params,
        "last_synced_at": None,
        "last_error": None,
    }
    sources[source["id"]] = source
    return source


def _finish_sync() -> bool:
    """Whether a sync still runs. Adds what it found once it is done."""
    if not sync["started"]:
        return False
    if time.monotonic() - sync["started"] < SYNC_S:
        return True
    sync["started"] = 0.0
    sync["finished"] = datetime.now(UTC)
    _add_videos(12, sync["finished"])
    return False


def _check_topics() -> None:
    interval = config.load().discover.interval_hours
    active = sum(s["kind"] == "topic" and s["enabled"] for s in sources.values())
    if active < MAX_TOPICS[interval]:
        return
    longer = next((hours for hours, most in MAX_TOPICS.items() if most > active), None)
    raise api_error(
        422,
        "too_many_topics",
        "Too many topics.",
        max=MAX_TOPICS[interval],
        suggested_interval=longer,
    )


def _video(video_id: str) -> dict[str, Any]:
    if video_id not in videos:
        raise api_error(404, "video_not_found", "Unknown video.")
    return videos[video_id]


@router.get("/api/discover/feed")
def feed(
    as_of: datetime,
    view: str = "default",
    source: str | None = None,
    min_duration_s: int = 0,
    language: str | None = None,
    license: str | None = None,
    days: int | None = None,
    cursor: int = 0,
    limit: int = 24,
) -> dict[str, Any]:
    def visible(video: dict[str, Any]) -> bool:
        if view != "default":
            return bool(video["mark"] == view)
        return video["mark"] != "hidden" and video["channel_id"] not in hidden_channels

    oldest = datetime.now(UTC) - timedelta(days=days or 3650)
    found = [
        video
        for video_id, video in videos.items()
        if first_seen[video_id] <= as_of
        and visible(video)
        and source in (None, video_source[video_id])
        and video["duration_s"] >= min_duration_s
        and language in (None, video["language"])
        and license in (None, video["license"])
        and datetime.fromisoformat(video["published_at"]) >= oldest
    ]
    end = cursor + limit
    return {
        "items": found[cursor:end],
        "next_cursor": str(end) if end < len(found) else None,
        "total": len(found),
    }


@router.get("/api/discover/status")
def status(since: datetime) -> dict[str, Any]:
    syncing = _finish_sync()
    return {
        "has_key": True,
        "syncing": syncing,
        "last_synced_at": sync["finished"].isoformat(),
        "last_error": None,
        "next_sync_at": None,
        "new_count": sum(seen > since for seen in first_seen.values()),
    }


@router.post("/api/discover/sync", status_code=202)
def start_sync() -> dict[str, bool]:
    sync["started"] = sync["started"] or time.monotonic()
    return {"syncing": True}


@router.get("/api/discover/sources")
def list_sources() -> list[dict[str, Any]]:
    return list(sources.values())


@router.post("/api/discover/sources", status_code=201)
def add_source(payload: dict[str, Any]) -> dict[str, Any]:
    label, params = payload.get("label", ""), payload["params"]
    if payload["kind"] == "topic":
        _check_topics()
    if payload["kind"] == "channel":
        channel = params["channel_id"]
        known = {v["channel_id"]: v["channel_title"] for v in videos.values()}
        if channel not in known and not channel.startswith("@"):
            raise api_error(404, "channel_not_found", "Unknown channel.")
        label = known.get(channel, channel.removeprefix("@"))
    return _add_source(payload["kind"], label, params)


@router.patch("/api/discover/sources/{source_id}")
def update_source(source_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    source = sources[source_id]
    if source["kind"] == "topic" and payload.get("enabled") and not source["enabled"]:
        _check_topics()
    source.update(payload)
    return source


@router.delete("/api/discover/sources/{source_id}", status_code=204)
def delete_source(source_id: str) -> None:
    sources.pop(source_id)


@router.put("/api/discover/videos/{video_id}/mark", status_code=204)
def mark(video_id: str, payload: dict[str, Any]) -> None:
    _video(video_id)["mark"] = payload["state"]


@router.post("/api/discover/seen", status_code=204)
def seen(payload: dict[str, list[str]]) -> None:
    for video_id in payload["video_ids"]:
        _video(video_id)["is_new"] = False


@router.get("/api/discover/videos/{video_id}")
def video_detail(video_id: str, request: Request) -> dict[str, Any]:
    path = f"/media/fake-player/{video_id}"
    return _video(video_id) | {"embed_url": request.app.state.security.sign(path)}


@router.get("/media/fake-player/{video_id}", response_class=HTMLResponse)
def player(video_id: str) -> str:
    return f"<body style='background:#000;color:#fff;font:1rem sans-serif'>Player {video_id}</body>"


@router.get("/api/discover/hidden-channels")
def list_hidden_channels() -> list[dict[str, str]]:
    return [{"channel_id": key, "channel_title": value} for key, value in hidden_channels.items()]


@router.put("/api/discover/hidden-channels/{channel_id}", status_code=204)
def hide_channel(channel_id: str) -> None:
    titles = {v["channel_id"]: v["channel_title"] for v in videos.values()}
    hidden_channels[channel_id] = titles[channel_id]


@router.delete("/api/discover/hidden-channels/{channel_id}", status_code=204)
def show_channel(channel_id: str) -> None:
    hidden_channels.pop(channel_id, None)


@router.get("/api/discover/quota")
def quota() -> dict[str, Any]:
    return {
        "search": {"used": sync["searches"], "limit": 100, "reserved": 20},
        "general": {"used": 210, "limit": 10_000},
        "resets_at": (datetime.now(UTC) + timedelta(hours=9)).isoformat(),
        "max_topics": MAX_TOPICS,
    }


@router.get("/api/discover/categories")
def categories(region: str) -> list[dict[str, str]]:
    return [
        {"id": "10", "title": "Muziek"},
        {"id": "20", "title": "Games"},
        {"id": "27", "title": "Onderwijs"},
        {"id": "28", "title": "Wetenschap en technologie"},
    ]


def install() -> None:
    _add_source("popular", "", {"region": "NL"})
    _add_source("topic", "Moestuin", {"query": "moestuin", "region": "NL"})
    _add_source("topic", "Ondernemen", {"query": "zelf ondernemen", "region": "NL"})
    _add_videos(60, datetime.now(UTC) - timedelta(minutes=30))
    # First, so these answer instead of any real route with the same path.
    api_router.routes[:0] = router.routes
