"""The feed (docs/API.md, "Discover")."""

from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import AwareDatetime, BaseModel, Field

from .. import config, rights
from ..db import feed_store
from ..db.feed_store import FeedItem, FeedQuery, FeedSource, View
from ..discover import embed, planning
from ..discover.service import SECRET, feed_service
from ..discover.youtube import CHANNEL_ID, VIDEO_ID, YouTubeError
from .errors import api_error, too_many_topics

router = APIRouter(tags=["discover"])

VideoId = Annotated[str, Path(pattern=f"^{VIDEO_ID.pattern}$")]
ChannelId = Annotated[str, Path(pattern=f"^{CHANNEL_ID.pattern}$")]
Region = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
CategoryId = Annotated[str, Field(pattern=r"^\d{1,4}$")]

_STATUS = {
    "channel_not_found": 404,
    "key_missing": 409,
    "key_invalid": 403,
    "api_not_enabled": 403,
    "quota_exceeded": 429,
    "offline": 503,
}


def _youtube_error(error: YouTubeError) -> HTTPException:
    return api_error(_STATUS.get(error.code, 502), error.code, "YouTube did not answer the call.")


# --------------------------------------------------------------------------
# Feed
# --------------------------------------------------------------------------


class Mark(BaseModel):
    state: Literal["seen", "saved", "hidden"] | None


class Seen(BaseModel):
    video_ids: list[Annotated[str, Field(pattern=f"^{VIDEO_ID.pattern}$")]] = Field(max_length=500)


def _video_out(item: FeedItem) -> dict[str, Any]:
    video = asdict(item.video)
    return video | {
        "is_new": item.mark is None,
        "mark": item.mark,
        "clip_count": item.clip_count,
        "url": f"https://www.youtube.com/watch?v={item.video.video_id}",
    }


def _encode_cursor(as_of: datetime, sort_key: str) -> str:
    return base64.urlsafe_b64encode(json.dumps([as_of.isoformat(), sort_key]).encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        as_of, sort_key = json.loads(base64.urlsafe_b64decode(cursor))
        moment = datetime.fromisoformat(as_of)
        if not isinstance(sort_key, str) or moment.tzinfo is None:
            raise ValueError("unexpected content")
    except (TypeError, ValueError) as exc:
        raise api_error(422, "bad_cursor", "The cursor is not valid.") from exc
    return moment, sort_key


def _filters(
    source: str | None = None,
    region: Annotated[Region | None, Query()] = None,
    category: Annotated[CategoryId | None, Query()] = None,
    days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    min_duration_s: Annotated[int | None, Query(ge=0)] = None,
    language: Annotated[str | None, Query(pattern=r"^[a-z]{2,3}$")] = None,
    license: Literal["youtube", "creativeCommon"] | None = None,
) -> dict[str, Any]:
    """The filters the user chose. What is left out keeps the value of the settings."""
    return {name: value for name, value in locals().items() if value is not None}


Filters = Annotated[dict[str, Any], Depends(_filters)]


def _query(filters: dict[str, Any], as_of: datetime, view: View = "default") -> FeedQuery:
    discover = config.load().discover
    # What the user saved or hid on purpose is always shown there.
    hidden: dict[str, Any] = (
        {"min_duration_s": discover.hide_shorter_than_s, "hide_live": discover.hide_live}
        if view in ("default", "mine")
        else {}
    )
    return FeedQuery(as_of=as_of, default_region=discover.region, view=view, **hidden | filters)


@router.get("/api/discover/feed")
def get_feed(
    filters: Filters,
    view: View = "default",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    as_of: AwareDatetime | None = None,
) -> dict[str, Any]:
    now = planning.now_utc()
    moment, after = _decode_cursor(cursor) if cursor else (as_of or now, None)
    query = _query(filters, moment, view)
    items, total = feed_store.feed(query, now, limit=limit + 1, after=after)
    page = items[:limit]
    more = len(items) > limit
    return {
        "items": [_video_out(item) for item in page],
        "next_cursor": _encode_cursor(moment, page[-1].sort_key) if more else None,
        "total": total,
    }


@router.get("/api/discover/videos/{video_id}")
def get_video(video_id: VideoId, request: Request) -> dict[str, Any]:
    item = feed_store.get_item(video_id, planning.now_utc())
    if item is None:
        raise api_error(404, "video_not_found", "This video is not in the feed.")
    path = f"/media/embed/{video_id}"
    return _video_out(item) | {
        "embed_url": request.app.state.security.sign(path),
        "credit": rights.credit_for(rights.known_video(None, video_id)),
    }


@router.get("/media/embed/{video_id}")
def get_player(video_id: VideoId, request: Request) -> HTMLResponse:
    return HTMLResponse(
        embed.page(video_id, config.load().general.language),
        headers=embed.headers(request.app.state.security.origins),
    )


@router.put("/api/discover/videos/{video_id}/mark", status_code=204)
def put_mark(video_id: VideoId, payload: Mark) -> None:
    # Without a mark the video would count as new again.
    feed_store.set_mark(video_id, payload.state or "seen", planning.now_utc())


@router.post("/api/discover/seen", status_code=204)
def post_seen(payload: Seen) -> None:
    feed_store.mark_seen(payload.video_ids, planning.now_utc())


# --------------------------------------------------------------------------
# Hidden channels
# --------------------------------------------------------------------------


@router.get("/api/discover/hidden-channels")
def get_hidden_channels() -> list[dict[str, Any]]:
    return [asdict(channel) for channel in feed_store.list_hidden_channels()]


@router.put("/api/discover/hidden-channels/{channel_id}", status_code=204)
def hide_channel(channel_id: ChannelId) -> None:
    feed_store.hide_channel(channel_id, planning.now_utc())


@router.delete("/api/discover/hidden-channels/{channel_id}", status_code=204)
def show_channel(channel_id: ChannelId) -> None:
    feed_store.show_channel(channel_id)


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------


class SourceParams(BaseModel):
    region: Region | None = None
    category_id: CategoryId | None = None
    query: str | None = Field(default=None, max_length=100)
    channel_id: str | None = Field(default=None, max_length=200)


class SourceIn(BaseModel):
    kind: Literal["popular", "topic", "channel"]
    label: str = Field(default="", max_length=100)
    params: SourceParams = Field(default_factory=SourceParams)
    #: This channel is of the user.
    own: bool = False


class SourcePatch(BaseModel):
    label: str | None = Field(default=None, max_length=100)
    enabled: bool | None = None
    params: SourceParams | None = None
    own: bool | None = None


def _public_params(source: FeedSource, region: str) -> dict[str, str]:
    if source.kind == "channel":
        return {"channel_id": source.params["channel_id"]}
    return {"region": region} | source.params


def _set_own(source: FeedSource, own: bool) -> None:
    if source.kind == "channel":
        source.params = {"channel_id": source.params["channel_id"]} | ({"own": "1"} if own else {})


def _source_out(source: FeedSource, region: str) -> dict[str, Any]:
    params = _public_params(source, region)
    return {
        "id": source.id,
        "kind": source.kind,
        "label": source.label,
        "enabled": source.enabled,
        "own": "own" in source.params,
        "params": params,
        "last_synced_at": source.last_synced_at,
        "last_error": feed_service.current_error(source),
    }


def _clean_params(kind: str, params: SourceParams) -> dict[str, str]:
    """Keep what belongs to this kind of source. Channels are looked up separately."""
    allowed = {"popular": ("region", "category_id"), "topic": ("region", "query")}[kind]
    cleaned = {
        name: value.strip()
        for name, value in params.model_dump(include=set(allowed)).items()
        if value and value.strip()
    }
    if kind == "topic" and "query" not in cleaned:
        raise api_error(422, "invalid_source", "A topic needs a search term.")
    return cleaned


def _check_topics(adding: FeedSource) -> None:
    """Refuse a topic that does not fit in the quota at the chosen interval."""
    if adding.kind != "topic":
        return
    try:
        planning.validate_interval(
            config.load().discover.interval_hours, feed_store.count_topics() + 1
        )
    except planning.TooManyTopicsError as exc:
        raise too_many_topics(exc) from exc


def _enable(source: FeedSource) -> bool:
    """Switch a source on. False when it was on already."""
    if source.enabled:
        return False
    _check_topics(source)
    source.enabled = True
    feed_store.update_source(source)
    return True


def _identity(source: FeedSource, region: str) -> dict[str, str]:
    """What makes two sources the same. Without a region, a source follows the settings."""
    params = _public_params(source, region)
    return {"kind": source.kind} | {name: value.casefold() for name, value in params.items()}


def _add(source: FeedSource) -> tuple[FeedSource, bool]:
    """Store a source, or switch one that exists on again. Also tells whether that
    changed anything: a source that was already there costs no search."""
    region = config.load().discover.region
    for existing in feed_store.list_sources():
        if _identity(existing, region) == _identity(source, region):
            if "own" in source.params:
                _set_own(existing, True)
                feed_store.update_source(existing)
            return existing, _enable(existing)
    _check_topics(source)
    return feed_store.add_source(source, planning.now_utc()), True


@router.get("/api/discover/sources")
def get_sources() -> list[dict[str, Any]]:
    region = config.load().discover.region
    return [_source_out(source, region) for source in feed_store.list_sources()]


@router.post("/api/discover/sources", status_code=201)
async def post_source(payload: SourceIn, response: Response) -> dict[str, Any]:
    if payload.kind == "channel":
        try:
            channel = await feed_service.find_channel(payload.params.channel_id or "")
        except YouTubeError as exc:
            raise _youtube_error(exc) from exc
        source = FeedSource("channel", channel.title, {"channel_id": channel.channel_id})
        _set_own(source, payload.own)
    else:
        params = _clean_params(payload.kind, payload.params)
        source = FeedSource(payload.kind, payload.label.strip() or params.get("query", ""), params)
    source, changed = await asyncio.to_thread(_add, source)
    if changed:
        feed_service.request_sync([source.id], manual=True)
    else:
        response.status_code = 200
    return _source_out(source, config.load().discover.region)


def _apply(source_id: str, payload: SourcePatch) -> tuple[FeedSource, bool]:
    """Change a source. Also tells whether its list has to be fetched again."""
    source = feed_store.get_source(source_id)
    if source is None:
        raise api_error(404, "source_not_found", "This source does not exist.")
    before = (source.enabled, source.params)
    if source.kind != "channel":  # a channel has the name and ID that YouTube gives it
        if payload.params is not None:
            source.params = _clean_params(source.kind, payload.params)
        if payload.label is not None:
            source.label = payload.label.strip() or source.params.get("query", "")
    changed = before != (source.enabled, source.params)
    if payload.own is not None:
        _set_own(source, payload.own)
    if payload.enabled:
        changed |= _enable(source)
    elif payload.enabled is False:
        source.enabled = False
    feed_store.update_source(source)
    return source, source.enabled and changed


@router.patch("/api/discover/sources/{source_id}")
async def patch_source(source_id: str, payload: SourcePatch) -> dict[str, Any]:
    if payload.params is None:
        source, changed = await asyncio.to_thread(_apply, source_id, payload)
    else:
        source, changed = await feed_service.change(_apply, source_id, payload)
    if changed:
        feed_service.request_sync([source.id], manual=True)
    return _source_out(source, config.load().discover.region)


@router.delete("/api/discover/sources/{source_id}", status_code=204)
def delete_source(source_id: str) -> None:
    if not feed_store.delete_source(source_id):
        raise api_error(404, "source_not_found", "This source does not exist.")


# --------------------------------------------------------------------------
# Status and synchronisation
# --------------------------------------------------------------------------

#: The error the user should solve first.
_WORST_FIRST = ("key_invalid", "api_not_enabled", "offline", "quota_exceeded")


def _worst(errors: list[str]) -> str | None:
    return next((code for code in _WORST_FIRST if code in errors), errors[0] if errors else None)


@router.get("/api/discover/status")
def get_status(
    filters: Filters,
    since: AwareDatetime | None = None,
    view: Literal["default", "mine"] = "default",
) -> dict[str, Any]:
    now = planning.now_utc()
    has_key = config.get_secret(SECRET) is not None
    # Asked before the result is read. The other way round, a sync that ends in between
    # looks finished with the result of the one before.
    syncing = feed_service.syncing
    sources = feed_store.list_sources(enabled_only=True)
    next_sync = feed_service.next_sync_at(sources) if has_key else None
    return {
        "has_key": has_key,
        "syncing": syncing,
        "last_synced_at": max(
            (s.last_synced_at for s in sources if s.last_synced_at), default=None
        ),
        "last_error": _worst([e for s in sources if (e := feed_service.current_error(s))]),
        "next_sync_at": next_sync.isoformat() if next_sync else None,
        "new_count": (feed_store.count_new(_query(filters, now, view), since, now) if since else 0),
    }


def _check_can_sync(sources: list[FeedSource]) -> None:
    if config.get_secret(SECRET) is None:
        raise api_error(409, "key_missing", "There is no YouTube key.")
    used = feed_store.quota_used(planning.pacific_day(planning.now_utc()))
    only_topics = bool(sources) and all(source.kind == "topic" for source in sources)
    if used["general"] >= planning.LIMITS["general"] or (
        only_topics and used["search"] >= planning.LIMITS["search"]
    ):
        raise api_error(429, "quota_exceeded", "The quota of today is used up.")


@router.post("/api/discover/sync", status_code=202)
async def post_sync() -> dict[str, Any]:
    sources = await asyncio.to_thread(feed_store.list_sources, enabled_only=True)
    await asyncio.to_thread(_check_can_sync, sources)
    feed_service.request_sync([source.id for source in sources], manual=True)
    return {"syncing": feed_service.syncing}


@router.get("/api/discover/quota")
def get_quota() -> dict[str, Any]:
    now = planning.now_utc()
    used = feed_store.quota_used(planning.pacific_day(now))
    return {
        "search": {
            "used": used["search"],
            "limit": planning.LIMITS["search"],
            "reserved": planning.RESERVED_SEARCHES,
        },
        "general": {"used": used["general"], "limit": planning.LIMITS["general"]},
        "resets_at": planning.resets_at(now).isoformat(),
        "max_topics": {hours: planning.max_topics(hours) for hours in planning.INTERVALS},
    }


@router.get("/api/discover/categories")
async def get_categories(region: Annotated[Region | None, Query()] = None) -> list[dict[str, str]]:
    settings = config.load()
    try:
        categories = await feed_service.categories(
            region or settings.discover.region, settings.general.language or "en"
        )
    except YouTubeError as exc:
        raise _youtube_error(exc) from exc
    return [{"id": category.id, "title": category.title} for category in categories]


@router.get("/api/discover/regions")
async def get_regions() -> list[str]:
    try:
        return await feed_service.regions()
    except YouTubeError as exc:
        raise _youtube_error(exc) from exc


@router.post("/api/discover/test-key")
async def post_test_key() -> dict[str, Any]:
    code = await feed_service.test_key()
    return {"ok": code == "ok", "code": code}


@router.delete("/api/discover/data", status_code=204)
async def delete_data() -> None:
    await feed_service.delete_all()
