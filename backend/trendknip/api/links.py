"""A link the user pastes instead of choosing a video from the feed."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from .. import links, rights
from ..db import rights_store, store
from ..db.links_store import Link
from ..importers import refusals
from .errors import api_error
from .rights import ChoiceIn, refused
from .schemas import SourceOut

router = APIRouter(prefix="/api/links", tags=["links"])

STATUS = {"module_off": 409, "busy": 409, "link_busy": 409, "youtube_paused": 409, "disk_full": 507}
STATUS |= {"offline": 503, "site_unreachable": 503}

#: How often a lookup sees whether the user cancelled it.
CANCEL_CHECK_S = 0.3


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
    license: str | None
    credit: str | None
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
        license=video.license,
        credit=rights.credit_for(video),
        is_youtube=link.video_id is not None,
        project_job_id=latest.id if latest else None,
    )


@router.post("/check", response_model=CheckedLinkOut)
async def check_link(payload: LinkIn, request: Request) -> Any:
    lookup = asyncio.create_task(links.check(payload.url))
    try:
        while not (await asyncio.wait({lookup}, timeout=CANCEL_CHECK_S))[0]:
            if await request.is_disconnected():
                return Response(status_code=499)  # nobody reads this
        link = lookup.result()
    except links.LinkError as exc:
        extra = (
            {"paused_until": refusals.paused_until(refusals.YOUTUBE)}
            if exc.code == "youtube_paused"
            else {}
        )
        raise api_error(STATUS.get(exc.code, 422), exc.code, str(exc), **extra) from exc
    finally:
        lookup.cancel()
        await asyncio.wait({lookup})
    return await asyncio.to_thread(_describe, link)


@router.post("/{link_id}/source")
async def source_for_link(link_id: str, payload: ChoiceIn) -> SourceOut:
    try:
        source = await asyncio.to_thread(
            rights.source_for_link,
            link_id,
            payload.basis,
            payload.note,
            payload.contribution,
        )
    except rights.RightsError as exc:
        raise refused(exc) from exc
    return await asyncio.to_thread(SourceOut.of, source)
