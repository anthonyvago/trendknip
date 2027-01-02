"""Job lifecycle and the SSE progress stream."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from ..config import Settings
from ..config import load as load_settings
from ..db import rights_store, store
from ..db.models import Job, new_id
from ..jobs.events import FINAL_EVENTS, broker
from ..jobs.framer import framer
from ..jobs.queue import queue
from ..pipeline.reuse import copy_transcript, forget_transcript, same_speech_settings
from ..providers import ProviderError, build_provider, needs_notice
from ..security import Security
from .clips import list_clips_for_job
from .errors import api_error
from .media import thumbnail_url
from .rights import job_start
from .schemas import SourceOut

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobCreateIn(BaseModel):
    source_id: str
    #: The user agreed to import an unusually large video.
    confirm_large: bool = False
    #: Choose moments without AI, for this analysis only.
    without_ai: bool = False


class FramingOut(BaseModel):
    done: int
    total: int


class JobOut(BaseModel):
    id: str
    source_id: str
    status: str
    current_stage: str
    #: The website refused another video, so this download waits until then.
    paused_until: str | None
    #: The user put this job before the others.
    is_first: bool
    #: While it waits: its place among those that wait for the same, and the job that is busy.
    place: int | None
    waits_for: str | None
    progress: float
    error_code: str | None
    error: str | None
    #: With ``disk_full``.
    needed_bytes: int | None
    free_bytes: int | None
    provider: str
    created_at: str
    updated_at: str
    started_at: str | None
    finished_at: str | None
    clip_count: int
    #: Clips whose framing is ready, and of how many. None once nothing goes on.
    framing: FramingOut | None
    approved_count: int
    thumbnail_url: str | None
    source: SourceOut | None


def _job_out(
    job: Job, source: SourceOut | None, clips: store.ClipCounts, security: Security
) -> JobOut:
    place, waits_for = queue.line(job.id) or (None, None)
    framing = framer.progress(job.id)
    return JobOut(
        id=job.id,
        source_id=job.source_id,
        status=job.status,
        current_stage=job.current_stage,
        paused_until=queue.paused_until(job.id),
        is_first=queue.is_first(job.id),
        place=place,
        waits_for=waits_for,
        progress=job.progress,
        error_code=job.error_code,
        error=job.error,
        needed_bytes=job.needed_bytes,
        free_bytes=job.free_bytes,
        provider=job.provider,
        created_at=job.created_at,
        updated_at=job.updated_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        clip_count=clips.total,
        framing=FramingOut(done=framing[0], total=framing[1]) if framing else None,
        approved_count=clips.approved,
        thumbnail_url=thumbnail_url(security, source) if source else None,
        source=source,
    )


async def _respond(job_id: str, request: Request) -> JobOut:
    """The current state of a job, or a 404."""

    def read() -> JobOut:
        job = store.get_job(job_id)
        if job is None:
            raise api_error(404, "job_not_found", "Job not found.")
        source = store.get_source(job.source_id)
        clips = store.count_clips(job_id).get(job_id, store.ClipCounts())
        return _job_out(
            job, SourceOut.of(source) if source else None, clips, request.app.state.security
        )

    return await asyncio.to_thread(read)


def _settings_to_start(*, without_ai: bool = False) -> Settings:
    """The current settings, or a 409 when an analysis with them cannot succeed.

    Without this check a missing key would only show after minutes of transcribing.
    """
    settings = load_settings()
    if without_ai:
        settings.active_provider = "quick"
    provider = settings.active_provider
    if needs_notice(settings):
        raise api_error(
            409,
            "ai_notice_required",
            "The user has not been told that text goes to this service.",
            provider=provider,
            server=settings.receiver(provider),
        )
    if provider != "quick":
        try:
            build_provider(provider, settings).check_ready()
        except ProviderError as exc:
            raise api_error(409, exc.code, str(exc), provider=provider) from exc
    return settings


@router.post("", status_code=201)
async def create_job(payload: JobCreateIn, request: Request) -> JobOut:
    """Queue an analysis. The job keeps its own copy of the settings."""

    def create() -> str:
        settings = _settings_to_start(without_ai=payload.without_ai)
        job = Job(
            id=new_id(),
            source_id=payload.source_id,
            provider=settings.active_provider,
            settings=settings.model_dump(mode="json"),
        )
        with job_start(payload.source_id, confirm_large=payload.confirm_large) as source:
            copy_transcript(job, source)
            return store.create_job(job).id

    job_id = await asyncio.to_thread(create)
    job = await _respond(job_id, request)
    queue.notify()
    return job


@router.get("")
async def list_jobs(request: Request) -> list[JobOut]:
    def read() -> list[JobOut]:
        rights = rights_store.get_all()
        sources = {
            source.id: SourceOut.with_rights(source, rights.get(source.id))
            for source in store.list_sources()
        }
        clips = store.count_clips()
        return [
            _job_out(
                job,
                sources.get(job.source_id),
                clips.get(job.id, store.ClipCounts()),
                request.app.state.security,
            )
            for job in store.list_jobs()
        ]

    return await asyncio.to_thread(read)


@router.get("/{job_id}")
async def get_job(job_id: str, request: Request) -> JobOut:
    return await _respond(job_id, request)


@router.get("/{job_id}/events")
async def job_events(job_id: str, request: Request) -> EventSourceResponse:
    """Stream progress for a job as Server-Sent Events."""
    await _respond(job_id, request)

    async def stream() -> AsyncIterator[dict[str, Any]]:
        with broker.subscribe(job_id) as events:
            # The current state first: a client that connects halfway must not
            # wait for the next progress tick to show something.
            snapshot = await _respond(job_id, request)
            yield {"event": "snapshot", "data": snapshot.model_dump_json()}
            if snapshot.status in FINAL_EVENTS:
                return
            async for event in events:
                yield {"event": event.type, "data": json.dumps(event.data)}

    return EventSourceResponse(stream())


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: str, request: Request) -> JobOut:
    job = await _respond(job_id, request)
    # Not in a thread: the queue decides on the event loop what a job is doing.
    if not queue.cancel(job_id):
        raise api_error(409, "job_not_active", f"The job is already {job.status}.")
    return await _respond(job_id, request)


@router.post("/{job_id}/first")
async def put_job_first(job_id: str, request: Request) -> JobOut:
    """Let a waiting job go before the others. What is running is not interrupted."""
    await _respond(job_id, request)
    if not queue.put_first(job_id):
        raise api_error(409, "job_not_waiting", "The job does not wait for its turn.")
    return await _respond(job_id, request)


@router.post("/{job_id}/retry")
async def retry_job(job_id: str, request: Request) -> JobOut:
    """Requeue a failed or cancelled job, which resumes at the stage that stopped.

    While there are no clips yet, the job takes over the current settings: a
    missing key or model is usually fixed there. Once there are clips, the job
    keeps the settings they were made with.
    """
    job = await _respond(job_id, request)
    if job.status not in ("failed", "cancelled"):
        raise api_error(409, "job_active", f"The job is {job.status}.")

    def requeue() -> None:
        settings = None if job.clip_count else _settings_to_start()
        new = settings.model_dump(mode="json") if settings else None
        with job_start(job.source_id):
            before = store.get_job(job_id)
            if new and before and not same_speech_settings(before.settings, new):
                forget_transcript(job_id)
            store.update_job(
                job_id,
                status="queued",
                error=None,
                error_code=None,
                needed_bytes=None,
                free_bytes=None,
                finished_at=None,
                crashes=0,
                put_first=0,
                provider=settings.active_provider if settings else None,
                settings=new,
            )

    await asyncio.to_thread(requeue)
    updated = await _respond(job_id, request)
    queue.notify()
    return updated


@router.get("/{job_id}/clips")
async def job_clips(job_id: str) -> Any:
    return await list_clips_for_job(job_id)
