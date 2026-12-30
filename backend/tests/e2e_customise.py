"""Fakes for frontend/e2e/customise.spec.ts, following docs/API.md.

They stand in for routes that other parts of the app build: the list of caption
styles, the updates of yt-dlp, the speech models, and the running exports.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter

from trendknip.api import api_router
from trendknip.customise import styles
from trendknip.db.models import utcnow
from trendknip.pipeline.captions import PRESETS, CaptionStyle

FONT_SCALES = {"Anton": 0.5769, "Inter": 0.6992, "Archivo": 0.6623}


def _builtin(style: CaptionStyle) -> dict[str, Any]:
    old = asdict(style)
    return {
        "id": style.key,
        "name": style.label,
        "size": style.size_ratio,
        "position": style.margin_v_ratio,
        "words_per_line": style.max_words,
        "box": {"color": style.box_colour, "opacity": round(1 - style.box_alpha / 255, 2)}
        if style.boxed
        else None,
        **{
            key: old[key]
            for key in (
                *("font", "primary", "accent", "outline", "outline_width", "shadow"),
                *("bold", "all_caps", "animation", "scale_percent"),
            )
        },
    }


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
    models: list[dict[str, Any]] = [
        {
            "id": name,
            "kind": "speech",
            "size_bytes": size,
            "installed": name == "small",
            "recommended": name == "small",
            "download": None,
        }
        for name, size in (
            ("tiny", 75_000_000),
            ("small", 484_000_000),
            ("large-v3", 3_090_000_000),
        )
    ]

    @router.get("/caption-styles")
    async def list_styles() -> list[dict[str, Any]]:
        builtin = [_builtin(style) | {"builtin": True} for style in PRESETS.values()]
        own = [style | {"builtin": False} for style in styles.all()]
        return [
            style | {"css_font_scale": FONT_SCALES[style["font"]]} for style in [*builtin, *own]
        ]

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

    @router.get("/models")
    async def list_models() -> list[dict[str, Any]]:
        return models

    @router.post("/models/{model_id}/download")
    async def download_model(model_id: str) -> None:
        next(m for m in models if m["id"] == model_id)["installed"] = True

    @router.delete("/models/{model_id}")
    async def delete_model(model_id: str) -> None:
        next(m for m in models if m["id"] == model_id)["installed"] = False

    @router.get("/exports/tasks")
    async def export_tasks() -> list[dict[str, Any]]:
        return []

    # First, so that they win from the real routes.
    api_router.routes[:0] = router.routes
