"""Files for the player: the source video, its thumbnail, and exported clips.

``<video>`` and ``<img>`` cannot send the session token, so these paths carry a
signature. They are chosen by id; a client never names a file.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from .. import paths
from ..config import export_folder, videos_export_folder
from ..config import load as load_settings
from ..db import store
from ..db.models import Source
from ..generate import styles
from ..jobs.previews import make_thumbnail, previews
from ..security import SIGNATURE_BLOCK_S, Security
from .errors import api_error
from .schemas import SourceOut

router = APIRouter(tags=["media"])

#: As long as its link stays the same. Only for this app.
THUMBNAIL_CACHE = f"private, max-age={SIGNATURE_BLOCK_S}"


def thumbnail_url(security: Security, source: Source | SourceOut) -> str | None:
    """The signed path of a still from the video. None without a picture."""
    # The still stays when the video itself has been cleaned up.
    if source.has_video and source.file_state != "pending":
        # Another file for the same video has another picture. Not a part of the signature.
        return f"{security.sign(f'/media/thumbnail/{source.id}')}&v={source.size_bytes}"
    return None


@router.get("/api/jobs/{job_id}/media")
async def job_media(job_id: str, request: Request) -> dict[str, Any]:
    """Where the player finds the video, or how far making a playable copy has come."""
    source = await asyncio.to_thread(_source_of, job_id)
    preview = await asyncio.to_thread(previews.get, source)
    if preview.file is None:
        return {"video_url": None, "progress": preview.progress}
    security: Security = request.app.state.security
    return {"video_url": security.sign(f"/media/source/{job_id}"), "progress": None}


@router.get("/api/exports/{export_id}/media")
async def export_media(export_id: str, request: Request) -> dict[str, str]:
    """Where the player finds an exported clip."""
    await asyncio.to_thread(_exported_file, export_id)
    security: Security = request.app.state.security
    return {"video_url": security.sign(f"/media/export/{export_id}")}


@router.get("/media/export/{export_id}")
async def exported_video(export_id: str) -> FileResponse:
    return FileResponse(await asyncio.to_thread(_exported_file, export_id), media_type="video/mp4")


@router.get("/media/source/{item_id}")
async def source_media(item_id: str) -> FileResponse:
    """The video of a job or a source. ``FileResponse`` answers range requests."""
    source = await asyncio.to_thread(_source_of, item_id)
    preview = await asyncio.to_thread(previews.get, source)
    if preview.file is None:
        raise api_error(409, "not_ready", "A playable copy is still being made.")
    return FileResponse(preview.file, media_type=preview.media_type)


@router.get("/media/thumbnail/{item_id}")
async def thumbnail(item_id: str) -> FileResponse:
    source = await asyncio.to_thread(_find_source, item_id)
    file = await asyncio.to_thread(make_thumbnail, source)
    if file is None:
        raise api_error(404, "media_missing", "This source has no picture.")
    return FileResponse(file, media_type="image/jpeg", headers={"Cache-Control": THUMBNAIL_CACHE})


@router.get("/media/style/{style_id}/{name}")
async def style_picture(style_id: str, name: str) -> FileResponse:
    """An example of a style, made by the user's own model."""
    found = await asyncio.to_thread(
        lambda: next(
            (
                file
                for file in (styles.pictures(style_id) if styles.find(style_id) else ())
                if file.stem == name
            ),
            None,
        )
    )
    if found is None:
        raise api_error(404, "media_missing", "There is no such picture.")
    return FileResponse(found, media_type="image/jpeg")


def _exported_file(export_id: str) -> Path:
    """The file of an export, if it is still the one that was made, in a folder for exports."""
    export = store.get_export(export_id)
    if export is None:
        raise api_error(404, "not_found", "There is no such export.")
    file = Path(export.path)
    # The other default as well: earlier clips stay there after a change.
    places = (paths.exports_dir(), export_folder(load_settings().export), videos_export_folder())
    folders = [place for place in places if place]
    if (
        file.suffix != ".mp4"
        or not any(paths.is_inside(file, folder) for folder in folders)
        or not file.is_file()
        or file.stat().st_size != export.size_bytes
    ):
        raise api_error(404, "media_missing", "The exported file is gone.")
    return file


def _find_source(item_id: str) -> Source:
    """Find a source by its own id or that of a job."""
    job = store.get_job(item_id)
    source = store.get_source(job.source_id if job else item_id)
    if source is None:
        raise api_error(404, "not_found", "There is no such video.")
    return source


def _source_of(item_id: str) -> Source:
    """Like :func:`_find_source`, and make sure its file may be served."""
    source = _find_source(item_id)
    file = Path(source.path)
    if (
        source.file_state != "present"
        or not paths.is_inside(file, paths.media_dir())
        or not file.is_file()
    ):
        raise api_error(404, "media_missing", "The video file is gone.")
    return source
