"""Export tasks."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter

from ..db import store
from ..jobs.exports import MediaMissing, exports
from ..pipeline.captions import UnknownStyle
from .errors import api_error
from .schemas import ExportTaskOut

router = APIRouter(prefix="/api", tags=["exports"])


@router.post("/clips/{clip_id}/export", status_code=202)
async def export_clip(clip_id: str) -> ExportTaskOut:
    """Render a clip in the background, as it is saved now."""
    clip = await asyncio.to_thread(store.get_clip, clip_id)
    if clip is None:
        raise api_error(404, "not_found", "There is no such clip.")
    try:
        task = await asyncio.to_thread(exports.submit, clip)
    except MediaMissing as exc:
        raise api_error(409, "media_missing", str(exc)) from exc
    except UnknownStyle as exc:
        raise api_error(422, "unknown_style", str(exc)) from exc
    return ExportTaskOut.of(task)


@router.get("/exports/tasks")
async def list_tasks() -> list[ExportTaskOut]:
    """Every task since the app started, oldest first."""
    return await asyncio.to_thread(lambda: [ExportTaskOut.of(t) for t in exports.tasks()])


@router.post("/exports/tasks/{task_id}/cancel")
async def cancel_task(task_id: str) -> ExportTaskOut:
    task = exports.cancel(task_id)
    if task is None:
        raise api_error(404, "not_found", "There is no such export.")
    return ExportTaskOut.of(task)
