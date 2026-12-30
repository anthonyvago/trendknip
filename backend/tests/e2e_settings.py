"""Fakes for the interface tests of Settings and First start.

Answers for services that need a key, a download, or the network. The routes follow
docs/API.md. They take precedence, so the tests stay the same when the real ones exist.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from trendknip import api, config, paths

router = APIRouter(prefix="/api")

MB = 1_000_000
_installed = {"tiny"}
_downloads: dict[str, float] = {}
_ollama_models = ["voorbeeld-klein"]

_MODELS = [
    ("tiny", "speech", 75 * MB),
    ("base", "speech", 145 * MB),
    ("small", "speech", 484 * MB),
    ("medium", "speech", 1530 * MB),
    ("large-v3", "speech", 3090 * MB),
    ("face_landmarker", "face", 4 * MB),
]


def _key_check(name: str) -> dict[str, Any]:
    """A key containing "wrong" is refused, any other key works."""
    key = config.get_secret(name)
    code = "key_missing" if key is None else "key_invalid" if "wrong" in key else "ok"
    return {"ok": code == "ok", "code": code}


@router.get("/ai/providers")
async def ai_providers() -> list[dict[str, Any]]:
    def keyed(name: str) -> dict[str, Any]:
        key = config.get_secret(name)
        code = "no_key" if key is None else "bad_key" if "wrong" in key else "ok"
        names = [f"{name}-groot", f"{name}-snel"] if code == "ok" else []
        return {
            "name": name,
            "requires_key": True,
            "has_key": key is not None,
            "available": code == "ok",
            "detail_code": code,
            "models": [{"id": model, "name": model} for model in names],
        }

    ollama = {
        "name": "ollama",
        "requires_key": False,
        "has_key": False,
        "available": True,
        "detail_code": "ok",
        "models": [{"id": model, "name": model} for model in _ollama_models],
    }
    return [*(keyed(name) for name in config.KEYED_PROVIDERS), ollama]


@router.post("/ai/ollama/pull")
async def ollama_pull(payload: dict[str, str]) -> EventSourceResponse:
    async def stream() -> AsyncIterator[dict[str, str]]:
        for part in range(1, 5):
            data = {"completed": part * 500 * MB, "total": 2000 * MB, "status": "pulling"}
            yield {"event": "progress", "data": json.dumps(data)}
            await asyncio.sleep(0.2)
        if payload["model"] == "bestaat-niet":
            yield {"event": "failed", "data": json.dumps({"error_code": "ai_model_missing"})}
            return
        _ollama_models.append(payload["model"])
        yield {"event": "done", "data": "{}"}

    return EventSourceResponse(stream())


@router.get("/models")
async def models() -> list[dict[str, Any]]:
    for model_id in list(_downloads):
        _downloads[model_id] += 0.4
        if _downloads[model_id] >= 1:
            del _downloads[model_id]
            _installed.add(model_id)
    return [
        {
            "id": model_id,
            "kind": kind,
            "size_bytes": size,
            "installed": model_id in _installed,
            "recommended": model_id == "small",
            "download": {"progress": _downloads[model_id], "error_code": None}
            if model_id in _downloads
            else None,
        }
        for model_id, kind, size in _MODELS
    ]


@router.post("/models/{model_id}/download", status_code=202)
async def download_model(model_id: str) -> None:
    _downloads[model_id] = 0.0


@router.delete("/models/{model_id}", status_code=204)
async def delete_model(model_id: str) -> None:
    _installed.discard(model_id)


@router.get("/storage")
async def storage() -> dict[str, Any]:
    return {
        "root": str(paths.root()),
        "free_bytes": 212_000 * MB,
        "media_bytes": 3_400 * MB,
        "work_bytes": 620 * MB,
        "exports_bytes": 910 * MB,
        "models_bytes": 488 * MB,
    }


@router.post("/discover/test-key")
async def test_youtube_key() -> dict[str, Any]:
    return _key_check("youtube_api_key")


@router.post("/publish/test")
async def test_postiz() -> dict[str, Any]:
    return _key_check("postiz_api_key")


@router.post("/reports", status_code=204)
async def report(payload: dict[str, str]) -> None:
    Path(payload["path"]).write_text("TrendKnip test report\n", encoding="utf-8")


def install() -> None:
    api.api_router.routes[:0] = router.routes
    # Every other test starts past the first start; onboarding.spec.ts turns it back on.
    settings = config.Settings()
    settings.general.terms_accepted_at = "2026-12-30T12:00:00Z"
    settings.general.onboarding_done = True
    settings.general.language = "nl"
    config.save(settings)
