"""Updates of yt-dlp. The app itself is updated by the desktop shell."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ..updates import ytdlp
from .errors import api_error

router = APIRouter(prefix="/api/updates", tags=["updates"])


class ActionIn(BaseModel):
    action: ytdlp.Action


@router.get("")
async def get_updates() -> dict[str, Any]:
    return {"ytdlp": await asyncio.to_thread(ytdlp.status)}


@router.post("/ytdlp", status_code=202)
async def start_action(payload: ActionIn) -> dict[str, Any]:
    try:
        await asyncio.to_thread(ytdlp.start, payload.action)
    except ytdlp.UpdateFailed as exc:
        raise api_error(409, exc.code, str(exc)) from exc
    return await get_updates()
