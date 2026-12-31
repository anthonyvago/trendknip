"""Fakes for the interface tests of Settings and First start.

Routes that other parts of the app still have to build, as docs/API.md describes them.
They take precedence. Remove a route here once the real one works in interface tests.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from trendknip import api, config

router = APIRouter(prefix="/api")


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
