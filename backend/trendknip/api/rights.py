"""The rights choice, and the way from a feed video to a source with a file."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import rights
from ..db import rights_store, store
from ..db.models import Source
from ..db.rights_store import Contribution
from ..importers import ImportFailed, ImportRequest, adding, run_import
from .claims import claim_source
from .errors import api_error
from .schemas import PathIn, SourceOut
from .sources import import_error

router = APIRouter(prefix="/api", tags=["rights"])

STATUS = {
    "video_not_found": 404,
    "link_expired": 404,
    "rights_required": 409,
    "file_required": 409,
    "confirm_large": 409,
    "note_required": 422,
    "license_not_cc": 422,
    "disk_full": 507,
}


class ChoiceIn(BaseModel):
    #: Without "made", which is not for a user to say.
    basis: Literal["own", "permission", "creative_commons"]
    note: str | None = Field(default=None, max_length=2000)
    contribution: list[Contribution] | None = Field(default=None, max_length=3)


class RightsIn(ChoiceIn):
    attribution: str | None = Field(default=None, max_length=1000)


def refused(error: rights.RightsError):
    return api_error(STATUS[error.code], error.code, str(error), **error.details)


def _find_source(source_id: str) -> Source:
    source = store.get_source(source_id)
    if source is None:
        raise api_error(404, "source_not_found", "Source not found.")
    return source


async def _get_source(source_id: str) -> Source:
    return await asyncio.to_thread(_find_source, source_id)


@contextlib.contextmanager
def job_start(source_id: str, *, confirm_large: bool = False) -> Iterator[Source]:
    """Create or requeue a job inside this block, so no job starts without permission.

    Answers with the errors docs/API.md names for ``POST /jobs``.
    """
    with claim_source(source_id):
        source = _find_source(source_id)
        try:
            rights.check_start(source, confirm_large=confirm_large)
        except rights.RightsError as exc:
            raise refused(exc) from exc
        yield source


@router.put("/sources/{source_id}/rights", response_model=SourceOut)
async def put_rights(source_id: str, payload: RightsIn) -> SourceOut:
    source = await _get_source(source_id)
    try:
        await asyncio.to_thread(
            rights.choose,
            source,
            payload.basis,
            payload.note,
            payload.attribution,
            payload.contribution,
        )
    except rights.RightsError as exc:
        raise refused(exc) from exc
    return SourceOut.of(source)


@router.post("/discover/videos/{video_id}/source", response_model=SourceOut)
async def source_for_video(video_id: str, payload: ChoiceIn) -> SourceOut:
    try:
        source = await asyncio.to_thread(
            rights.source_for_video,
            video_id,
            payload.basis,
            payload.note,
            payload.contribution,
        )
    except rights.RightsError as exc:
        raise refused(exc) from exc
    return SourceOut.of(source)


@router.get("/discover/videos/{video_id}/import-estimate")
async def estimate_video(video_id: str) -> rights.Estimate:
    try:
        return await asyncio.to_thread(rights.estimate_video, video_id)
    except rights.RightsError as exc:
        raise refused(exc) from exc


@router.get("/sources/{source_id}/import-estimate")
async def estimate_source(source_id: str) -> rights.Estimate:
    return await asyncio.to_thread(rights.estimate_source, await _get_source(source_id))


@router.post("/sources/{source_id}/file", response_model=SourceOut)
async def choose_file(source_id: str, payload: PathIn) -> SourceOut:
    """Attach a file. A failed job then continues with a retry."""
    with claim_source(source_id):
        source = await _get_source(source_id)
        if source.file_state == "present":
            raise api_error(409, "file_present", "This source already has a file.")
        if await asyncio.to_thread(rights_store.has_active_job, source_id):
            raise api_error(409, "busy", "This source is being processed.")
        try:
            request = ImportRequest(path=Path(payload.path), source=source)
            with adding.copying() as progress:
                return SourceOut.of(await run_import(request, progress))
        except ImportFailed as exc:
            raise import_error(exc) from exc
