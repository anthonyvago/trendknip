"""Stand-in for the publish API (docs/API.md) in the interface tests.

Keeps posts in memory and never contacts Postiz. The outcome depends on the
channel, so a test chooses what happens by choosing a channel:

* ``yt``, ``tt``: always work, but Postiz is away when deleting on ``tt``;
* ``ig``: Postiz refuses the first attempt, a retry works;
* ``li``: the first attempt ends without a known outcome.

Clips with ``todo`` in their id are not exported yet, those with ``cc`` have a
Creative Commons license.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Query

from trendknip import config
from trendknip.api import api_router
from trendknip.api.errors import api_error

router = APIRouter(prefix="/api/publish")
#: Only this one clip, so the real route keeps working for other tests.
export_router = APIRouter(prefix="/api/clips/publish-todo")

FIRST_ERROR = {"ig": "postiz_refused", "li": "unknown_outcome"}
MAX_POLLS = 2


def _channel(channel_id: str, name: str, provider: str, limit: int, **extra: Any) -> dict[str, Any]:
    defaults = {"picture": None, "disabled": False, "refresh_needed": False, "supported": True}
    text = {"text_limit": limit, "title_limit": None}
    return {"id": channel_id, "name": name, "provider": provider} | defaults | text | extra


CHANNELS = [
    _channel("yt", "Werkplaats TV", "youtube", 5000, title_limit=100),
    _channel("tt", "@werkplaats", "tiktok", 2000),
    _channel("ig", "werkplaats.foto", "instagram", 2200),
    _channel("li", "Werkplaats BV", "linkedin-page", 3000),
    _channel("fb", "Werkplaats", "facebook", 63206, refresh_needed=True),
    _channel("th", "werkplaats.threads", "threads", 500, supported=False),
]

exported: set[str] = set()
posts: dict[str, dict[str, Any]] = {}
polls: dict[str, int] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _final_status(post: dict[str, Any]) -> str:
    return "draft" if post["mode"] == "draft" else "scheduled"


def _advance(post: dict[str, Any]) -> None:
    """Every request moves an upload one step, so no test has to wait for a clock."""
    if post["status"] not in ("pending", "uploaded"):
        return
    polls[post["id"]] = polls.get(post["id"], 0) + 1
    post["progress"] = 0.5
    if polls[post["id"]] < MAX_POLLS:
        return
    code = FIRST_ERROR.get(post["integration_id"]) if not post["error_code"] else None
    post |= {
        "status": "failed" if code else _final_status(post),
        "error_code": code,
        "error": "Media type is not allowed" if code == "postiz_refused" else None,
        "progress": None,
    }


def _find(post_id: str) -> dict[str, Any]:
    if post_id not in posts:
        raise api_error(404, "not_found", "No such publication.")
    return posts[post_id]


@export_router.post("/export", status_code=202)
async def export() -> dict[str, Any]:
    exported.add("publish-todo")
    return {"id": "publish-task", "status": "done", "error_code": None}


@router.get("/channels")
async def channels() -> list[dict[str, Any]]:
    if config.get_secret("postiz_api_key") is None:
        raise api_error(409, "key_missing", "No Postiz key.")
    return CHANNELS


@router.post("/suggest")
async def suggest(payload: dict[str, str]) -> dict[str, Any]:
    from_other = "cc" in payload["clip_id"]
    attribution = "Bron: Open Atelier, CC BY" if from_other else ""
    text = f"Voorstel voor {payload['provider']}."
    return {
        "title": "Zo werkt een goede werkbank",
        "content": f"{text}\n\n{attribution}".strip(),
        "hashtags": ["werkplaats", "hout", "tips", "zelfmaken"],
        "attribution": attribution,
    }


def _problems(payload: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def add(index: int, field: str, code: str, **extra: Any) -> None:
        found.append({"index": index, "field": field, "code": code, **extra})

    if payload["mode"] == "schedule" and not payload.get("scheduled_at"):
        add(-1, "scheduled_at", "date_required")
    for index, item in enumerate(payload["items"]):
        channel = next(c for c in CHANNELS if c["id"] == item["integration_id"])
        if "todo" in item["clip_id"] and item["clip_id"] not in exported:
            add(index, "clip_id", "not_exported")
        if len(item["content"]) > channel["text_limit"]:
            add(index, "content", "text_too_long", limit=channel["text_limit"])
        if channel["title_limit"] and not item.get("title"):
            add(index, "title", "title_required")
        if "cc" in item["clip_id"]:
            if not item.get("attribution") or item["attribution"] not in item["content"]:
                add(index, "attribution", "attribution_required")
            if not payload.get("own_contribution"):
                add(-1, "own_contribution", "own_contribution_required")
    return found


@router.post("/validate")
async def validate(payload: dict[str, Any]) -> dict[str, Any]:
    return {"problems": _problems(payload)}


@router.post("", status_code=202)
async def publish(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if problems := _problems(payload):
        raise api_error(422, "validation_failed", "Not ready.", problems=problems)
    if payload["mode"] == "now" and not payload.get("confirmed"):
        raise api_error(409, "not_confirmed", "Posting now needs a confirmation.")
    created = []
    for item in payload["items"]:
        channel = next(c for c in CHANNELS if c["id"] == item["integration_id"])
        post = {
            "id": uuid.uuid4().hex,
            "export_id": f"export-{item['clip_id']}",
            "clip_id": item["clip_id"],
            "clip_title": item.get("title") or "Zo werkt een goede werkbank",
            "integration_id": channel["id"],
            "channel_name": channel["name"],
            "provider": channel["provider"],
            "mode": payload["mode"],
            "content": item["content"],
            "title": item.get("title", ""),
            "scheduled_at": payload.get("scheduled_at"),
            "status": "pending",
            "error_code": None,
            "error": None,
            "remote_url": None,
            "progress": 0,
            "retry_at": None,
            "created_at": _now(),
        }
        posts[post["id"]] = post
        created.append(dict(post))
    return created


@router.get("/calendar")
async def calendar(
    start: str = Query(alias="from"), end: str = Query(alias="to"), refresh: bool = False
) -> list[dict[str, Any]]:
    first, last = datetime.fromisoformat(start), datetime.fromisoformat(end)
    for post in posts.values():
        _advance(post)
        if refresh and post["mode"] == "now" and post["status"] == "scheduled":
            post |= {"status": "published", "remote_url": "https://www.youtube.com/shorts/x"}
    return [
        post
        for post in posts.values()
        if first <= datetime.fromisoformat(post["scheduled_at"] or post["created_at"]) < last
    ]


@router.get("/{post_id}")
async def get_post(post_id: str) -> dict[str, Any]:
    post = _find(post_id)
    _advance(post)
    return post


@router.post("/{post_id}/retry", status_code=202)
async def retry(post_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    post = _find(post_id)
    if post["error_code"] == "unknown_outcome" and not payload.get("confirmed"):
        raise api_error(409, "unknown_outcome", "The post may exist already.")
    # The error stays until the retry is done, which tells it from a first attempt.
    post |= {"status": "pending", "progress": 0}
    polls[post_id] = 0
    return post


@router.delete("/{post_id}", status_code=204)
async def delete(post_id: str, confirmed: bool = False) -> None:
    if _find(post_id)["integration_id"] == "tt" and not confirmed:
        raise api_error(502, "unreachable", "Postiz cannot be reached.")
    del posts[post_id]


def install() -> None:
    """Answer before the real routes do."""
    api_router.routes[:0] = [*export_router.routes, *router.routes]
