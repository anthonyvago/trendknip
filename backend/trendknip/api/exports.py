"""Export tasks."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from ..config import export_folder
from ..config import load as load_settings
from ..db import store
from ..errors import describe
from ..jobs import batches
from ..jobs.exports import MediaMissing, exports
from ..pipeline.captions import UnknownStyle
from .errors import api_error, disk_full
from .schemas import BatchOut, ExportTaskOut

router = APIRouter(prefix="/api", tags=["exports"])


class FolderOut(BaseModel):
    #: The newest clip, or the folder itself while it is empty.
    show: str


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


@router.post("/jobs/{job_id}/export", status_code=202)
async def export_approved(job_id: str) -> BatchOut:
    """Render every approved clip of a project that has no matching file yet."""

    def start() -> BatchOut:
        if store.get_job(job_id) is None:
            raise api_error(404, "job_not_found", "Job not found.")
        tasks, skipped = batches.start(job_id)
        return BatchOut(tasks=[ExportTaskOut.of(task) for task in tasks], skipped=skipped)

    try:
        return await asyncio.to_thread(start)
    except batches.NotEnoughSpace as exc:
        raise disk_full(exc.space, "batch_disk_full") from exc
    except MediaMissing as exc:
        raise api_error(409, "media_missing", str(exc)) from exc
    except UnknownStyle as exc:
        raise api_error(422, "unknown_style", str(exc)) from exc


@router.post("/exports/batches/{batch}/cancel")
async def cancel_batch(batch: str) -> list[ExportTaskOut]:
    def cancel() -> list[ExportTaskOut]:
        return [ExportTaskOut.of(task) for task in batches.cancel(batch)]

    return await asyncio.to_thread(cancel)


@router.post("/exports/folder")
async def open_folder() -> FolderOut:
    """What to show in Finder or Explorer to open the folder for clips. Makes the folder."""

    def find() -> FolderOut:
        folder = export_folder(load_settings().export)
        try:
            # Not the parents: a missing one means a disconnected drive.
            folder.mkdir(exist_ok=True)
            clips = [file for file in folder.glob("*.mp4") if file.is_file()]
            # Showing a file opens the folder it is in.
            newest = max(clips, key=lambda file: file.stat().st_mtime, default=folder)
        except OSError as exc:
            raise api_error(409, "folder_unavailable", describe(exc)) from exc
        return FolderOut(show=str(newest))

    return await asyncio.to_thread(find)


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
