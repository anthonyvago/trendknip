"""A link the user pastes instead of choosing a video from the feed."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import links, rights
from ..db import rights_store, store
from ..db.links_store import Link
from .errors import api_error
from .rights import ChoiceIn, refused
from .schemas import SourceOut

router = APIRouter(prefix="/api/links", tags=["links"])

STATUS = {"module_off": 409, "busy": 409, "offline": 503, "disk_full": 507}


class LinkIn(BaseModel):
    url: str = Field(min_length=1, max_length=10_000)


class CheckedLinkOut(BaseModel):
    link_id: str
    url: str
    site: str
    title: str
    channel: str | None
    duration_s: float | None
    estimated_bytes: int | None
    thumbnail: None = None
    license: Literal["creativeCommon"] | None
    is_youtube: bool
    project_job_id: str | None


def _describe(link: Link) -> CheckedLinkOut:
    video = rights.known_video(link.url, link.video_id)
    if video is None:
        raise api_error(404, "link_expired", "Look up this link again.")
    source = rights_store.find_by_url(link.url)
    jobs = store.list_jobs_for_source(source.id) if source else []
    latest = max(jobs, key=lambda job: job.created_at, default=None)
    duration_s = video.duration_s or None
    nominal = int(video.duration_s * rights.NOMINAL_BYTES_PER_S) or None
    return CheckedLinkOut(
        link_id=link.id,
        url=link.url,
        site=links.site_name(link),
        title=video.title,
        channel=video.channel,
        duration_s=duration_s,
        estimated_bytes=link.estimated_bytes or nominal,
        license="creativeCommon" if video.license else None,
        is_youtube=link.video_id is not None,
        project_job_id=latest.id if latest else None,
    )


@router.post("/check")
async def check_link(payload: LinkIn) -> CheckedLinkOut:
    try:
        link = await links.check(payload.url)
    except links.LinkError as exc:
        raise api_error(STATUS.get(exc.code, 422), exc.code, str(exc)) from exc
    return await asyncio.to_thread(_describe, link)


@router.post("/{link_id}/source")
async def source_for_link(link_id: str, payload: ChoiceIn) -> SourceOut:
    try:
        source = await asyncio.to_thread(
            rights.source_for_link, link_id, payload.basis, payload.note
        )
    except rights.RightsError as exc:
        raise refused(exc) from exc
    return await asyncio.to_thread(SourceOut.of, source)
