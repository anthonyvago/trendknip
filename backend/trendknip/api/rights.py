"""The rights choice, and the way from a feed video to a source with a file."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import rights
from ..db import rights_store, store
from ..db.models import Source
from ..db.rights_store import Basis
from ..importers.base import ImportFailed, ImportRequest
from ..importers.linked_file import LinkedFileImporter
from .errors import api_error
from .schemas import SourceOut

router = APIRouter(prefix="/api", tags=["rights"])

STATUS = {
    "video_not_found": 404,
    "rights_required": 409,
    "file_required": 409,
    "confirm_large": 409,
    "note_required": 422,
    "license_not_cc": 422,
    "unsupported_format": 415,
    "disk_full": 507,
}

#: Clips point at moments in the video, so another file must be the same video.
SAME_LENGTH_S = 2.0


class ChoiceIn(BaseModel):
    basis: Basis
    note: str = Field(default="", max_length=2000)


class RightsIn(ChoiceIn):
    attribution: str = Field(default="", max_length=1000)


class FileIn(BaseModel):
    path: str = Field(min_length=1)


def _refused(error: rights.RightsError):
    return api_error(STATUS[error.code], error.code, str(error), **error.details)


async def _get_source(source_id: str) -> Source:
    source = await asyncio.to_thread(store.get_source, source_id)
    if source is None:
        raise api_error(404, "source_not_found", "Source not found.")
    return source


async def check_job_start(source: Source, confirm_large: bool = False) -> None:
    """Call this before a job is created. Answers with the error the contract names."""
    try:
        await asyncio.to_thread(rights.check_start, source, confirm_large=confirm_large)
    except rights.RightsError as exc:
        raise _refused(exc) from exc


@router.put("/sources/{source_id}/rights", response_model=SourceOut)
async def put_rights(source_id: str, payload: RightsIn) -> SourceOut:
    source = await _get_source(source_id)
    try:
        await asyncio.to_thread(
            rights.choose, source, payload.basis, payload.note, payload.attribution
        )
    except rights.RightsError as exc:
        raise _refused(exc) from exc
    return SourceOut.of(source)


@router.post("/discover/videos/{video_id}/source", response_model=SourceOut)
async def source_for_video(video_id: str, payload: ChoiceIn) -> SourceOut:
    try:
        source = await asyncio.to_thread(
            rights.source_for_video, video_id, payload.basis, payload.note
        )
    except rights.RightsError as exc:
        raise _refused(exc) from exc
    return SourceOut.of(source)


@router.get("/discover/videos/{video_id}/import-estimate")
async def estimate_video(video_id: str) -> rights.Estimate:
    try:
        return await asyncio.to_thread(rights.estimate_video, video_id)
    except rights.RightsError as exc:
        raise _refused(exc) from exc


@router.get("/sources/{source_id}/import-estimate")
async def estimate_source(source_id: str) -> rights.Estimate:
    return await asyncio.to_thread(rights.estimate_source, await _get_source(source_id))


@router.post("/sources/{source_id}/file", response_model=SourceOut)
async def choose_file(source_id: str, payload: FileIn) -> SourceOut:
    """Attach a file. A failed job then continues with a retry."""
    source = await _get_source(source_id)
    if source.file_state == "present":
        raise api_error(409, "file_present", "This source already has a file.")
    if await asyncio.to_thread(rights_store.has_active_job, source_id):
        raise api_error(409, "busy", "This source is being processed.")
    try:
        updated = await LinkedFileImporter().run(
            ImportRequest(path=Path(payload.path), source=source), lambda _: None
        )
    except ImportFailed as exc:
        raise api_error(STATUS.get(exc.code, 422), exc.code, str(exc)) from exc

    another = abs(updated.duration_s - source.duration_s) > SAME_LENGTH_S
    if another and await asyncio.to_thread(rights_store.has_clips, source_id):
        Path(updated.path).unlink(missing_ok=True)
        raise api_error(422, "file_mismatch", "The clips belong to a video of another length.")
    await asyncio.to_thread(rights_store.save_file, updated)
    return SourceOut.of(updated)
