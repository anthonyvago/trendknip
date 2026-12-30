"""Fakes for the interface tests of Settings and First start.

Routes that other parts of the app still have to build, as docs/API.md describes them.
They take precedence. Remove a route here once the real one works in interface tests.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter

from trendknip import api, config, paths

router = APIRouter(prefix="/api")

MB = 1_000_000


def _key_check(name: str) -> dict[str, Any]:
    """A key containing "wrong" is refused, any other key works."""
    key = config.get_secret(name)
    code = "key_missing" if key is None else "key_invalid" if "wrong" in key else "ok"
    return {"ok": code == "ok", "code": code}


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
    settings = config.load()
    settings.general.terms_accepted_at = "2026-12-30T12:00:00Z"
    settings.general.onboarding_done = True
    settings.general.language = "nl"
    config.save(settings)
