"""Publishing through Postiz (docs/API.md, "Publish")."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable
from datetime import UTC
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel

from ..db import publish_store, store
from ..db.publish_store import Publication
from ..publish import connection, service, suggestions
from ..publish.client import RemoteChannel
from ..publish.errors import PublishError
from ..publish.providers import PROVIDERS
from ..publish.sender import sender
from ..publish.validation import Problem, PublishRequest, find_problems
from .errors import api_error


@contextlib.asynccontextmanager
async def _lifespan(_: Any) -> AsyncIterator[None]:
    await asyncio.to_thread(publish_store.fail_interrupted)
    yield


router = APIRouter(prefix="/api/publish", tags=["publish"], lifespan=_lifespan)

#: Everything not listed here is a conflict the user can solve: 409.
_STATUS = {
    "not_found": 404,
    "bad_address": 422,
    "https_required": 422,
    "unreachable": 502,
    "postiz_error": 502,
}


class ChannelOut(BaseModel):
    id: str
    name: str
    provider: str
    picture: str | None
    disabled: bool
    refresh_needed: bool
    supported: bool
    text_limit: int
    title_limit: int | None

    @classmethod
    def of(cls, channel: RemoteChannel) -> ChannelOut:
        provider = PROVIDERS.get(channel.identifier)
        picture = channel.picture or ""
        return cls(
            id=channel.id,
            name=channel.name,
            provider=channel.identifier,
            picture=picture if picture.startswith(("https://", "http://")) else None,
            disabled=channel.disabled,
            refresh_needed=channel.refreshNeeded,
            supported=provider is not None,
            text_limit=provider.text_limit if provider else 0,
            title_limit=provider.title_limit if provider else None,
        )


class PublicationOut(BaseModel):
    id: str
    export_id: str
    clip_id: str
    clip_title: str
    integration_id: str
    channel_name: str
    provider: str
    mode: str
    content: str
    title: str
    scheduled_at: str | None
    status: str
    progress: float | None
    error_code: str | None
    error: str | None
    retry_at: str | None
    remote_url: str | None
    created_at: str

    @classmethod
    def of(cls, publication: Publication) -> PublicationOut:
        values = vars(publication) | {"progress": sender.progress(publication.id)}
        return cls.model_validate(values)


class TestOut(BaseModel):
    ok: bool
    code: str


class SuggestIn(BaseModel):
    clip_id: str
    provider: str


class SuggestOut(BaseModel):
    title: str
    content: str
    hashtags: list[str]
    attribution: str


class ProblemsOut(BaseModel):
    problems: list[Problem]


class RetryIn(BaseModel):
    confirmed: bool = False


async def _run[T](work: Callable[[], T]) -> T:
    """Run blocking work and turn its failures into answers."""
    try:
        return await asyncio.to_thread(work)
    except PublishError as exc:
        raise _http_error(exc) from None


def _http_error(exc: PublishError) -> HTTPException:
    return api_error(_STATUS.get(exc.code, 409), exc.code, exc.message)


@router.post("/test")
async def test_connection() -> TestOut:
    try:
        await asyncio.to_thread(connection.test)
    except PublishError as exc:
        return TestOut(ok=False, code=exc.code)
    return TestOut(ok=True, code="ok")


@router.get("/channels")
async def channels() -> list[ChannelOut]:
    return [ChannelOut.of(channel) for channel in await _run(service.channels)]


@router.post("/suggest")
async def suggest(payload: SuggestIn) -> SuggestOut:
    if payload.provider not in PROVIDERS:
        raise api_error(422, "channel_unsupported", "This platform is not supported.")
    clip = await asyncio.to_thread(store.get_clip, payload.clip_id)
    if clip is None:
        raise api_error(404, "not_found", "Clip not found.")
    suggestion = await _run(lambda: suggestions.for_clip(clip, payload.provider))
    return SuggestOut(**vars(suggestion))


@router.post("/validate")
async def validate(payload: PublishRequest) -> ProblemsOut:
    return ProblemsOut(
        problems=await _run(lambda: find_problems(payload, service.channels())),
    )


@router.post("", status_code=202)
async def publish(payload: PublishRequest) -> list[PublicationOut]:
    try:
        publications = await _run(lambda: service.publish(payload))
    except service.ValidationFailed as exc:
        raise api_error(
            422,
            "validation_failed",
            "The request has problems.",
            problems=[problem.model_dump() for problem in exc.problems],
        ) from None
    return [PublicationOut.of(publication) for publication in publications]


@router.get("/calendar")
async def calendar(
    start: AwareDatetime | None = Query(default=None, alias="from"),
    end: AwareDatetime | None = Query(default=None, alias="to"),
    refresh: bool = False,
) -> list[PublicationOut]:
    publications = await _run(
        lambda: service.calendar(_stored(start), _stored(end), ask_postiz=refresh)
    )
    return [PublicationOut.of(publication) for publication in publications]


@router.get("/{publication_id}")
async def get_publication(publication_id: str) -> PublicationOut:
    return PublicationOut.of(await _run(lambda: service.get(publication_id)))


@router.post("/{publication_id}/retry")
async def retry(publication_id: str, payload: RetryIn | None = None) -> PublicationOut:
    confirmed = payload is not None and payload.confirmed
    return PublicationOut.of(await _run(lambda: service.retry(publication_id, confirmed=confirmed)))


@router.delete("/{publication_id}", status_code=204)
async def delete(publication_id: str, confirmed: bool = False) -> None:
    await _run(lambda: service.remove(publication_id, confirmed=confirmed))


def _stored(moment: AwareDatetime | None) -> str | None:
    """A time in the form the database compares with."""
    return moment.astimezone(UTC).isoformat(timespec="seconds") if moment else None
