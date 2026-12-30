"""Fake for the updates of yt-dlp in frontend/e2e/customise.spec.ts, following docs/API.md."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from trendknip.api import api_router
from trendknip.db.models import utcnow


def install() -> None:
    router = APIRouter(prefix="/api")
    ytdlp: dict[str, Any] = {
        "active": "2026.12.01",
        "bundled": "2026.12.01",
        "latest": None,
        "previous": None,
        "state": "idle",
        "error_code": None,
        "checked_at": None,
    }

    @router.get("/updates")
    async def updates() -> dict[str, Any]:
        return {"ytdlp": ytdlp}

    @router.post("/updates/ytdlp")
    async def update_ytdlp(payload: dict[str, str]) -> None:
        if payload["action"] == "check":
            ytdlp.update(latest="2026.12.28", checked_at=utcnow())
        elif payload["action"] == "update":
            ytdlp.update(active=ytdlp["latest"], previous=ytdlp["active"])
        else:
            ytdlp.update(active=ytdlp["previous"], previous=ytdlp["active"])

    # First, so that they win from the real routes.
    api_router.routes[:0] = router.routes
