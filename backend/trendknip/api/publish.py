"""Publishing through Postiz (docs/API.md, "Publish")."""

from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC
from functools import partial
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict

from ..db import publish_store, store
from ..db.publish_store import Publication
from ..publish import by_hand, connection, service, suggestions
from ..publish.client import RemoteChannel
from ..publish.errors import PublishError
from ..publish.providers import PROVIDERS
from ..publish.sender import sender
from ..publish.validation import Id, Problem, PublishRequest, Text, find_problems
from .errors import api_error


@contextlib.asynccontextmanager
async def _lifespan(_: Any) -> AsyncIterator[None]:
    await asyncio.to_thread(publish_store.fail_interrupted)
    yield


router = APIRouter(prefix="/api/publish", tags=["publish"], lifespan=_lifespan)

#: Calls to Postiz wait here. In the shared pool, a slow server would leave no
#: threads for the rest of the app.
_postiz_calls = ThreadPoolExecutor(max_workers=4, thread_name_prefix="postiz")


class _SharedRefresh:
    """Everyone who asks for a refresh while one is running gets that one."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: Future[None] | None = None

    def start(self) -> Future[None]:
        with self._lock:
            if self._running is None or self._running.done():
                self._running = _postiz_calls.submit(service.ask_postiz)
            return self._running


_refresh = _SharedRefresh()

#: Everything not listed here is a conflict the user can solve: 409.
_STATUS = {
    "not_found": 404,
    "bad_address": 422,
    "https_required": 422,
    "invalid_request": 422,
    "date_in_future": 422,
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
    settings: dict[str, Any]
    own_contribution: str
    scheduled_at: str | None
    status: str
    progress: float | None
    error_code: str | None
    error: str | None
    retry_at: str | None
    remote_url: str | None
    created_at: str
    #: The clip looks or sounds different now than in this post.
    clip_changed: bool

    @classmethod
    def of(cls, publication: Publication, *, clip_changed: bool = False) -> PublicationOut:
        values = vars(publication) | {
            "progress": sender.progress(publication.id),
            "clip_changed": clip_changed,
        }
        return cls.model_validate(values)


def _with_changes(publications: list[Publication]) -> list[PublicationOut]:
    """For a worker thread: it looks at every clip."""
    changed = service.changed_since(publications)
    return [PublicationOut.of(p, clip_changed=p.id in changed) for p in publications]


class TestOut(BaseModel):
    ok: bool
    code: str


class SuggestIn(BaseModel):
    clip_id: Id
    provider: str


class SuggestOut(BaseModel):
    title: str
    content: str
    hashtags: list[str]
    attribution: str


class TextsIn(BaseModel):
    title: Text
    content: Text


class TextsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    content: str
    edited: bool
    attribution: str
    title_limit: int | None
    text_limit: int


class ByHandIn(BaseModel):
    clip_id: Id
    platform: str
    posted_at: AwareDatetime


class ProblemsOut(BaseModel):
    problems: list[Problem]


class RetryIn(BaseModel):
    accept: list[str] = []


async def _ask_postiz[T](work: Callable[[], T]) -> T:
    """Run work that waits for Postiz, and turn its failures into answers."""
    with _explained():
        return await asyncio.get_running_loop().run_in_executor(_postiz_calls, work)


async def _read[T](work: Callable[[], T]) -> T:
    """Run work that only needs this computer."""
    with _explained():
        return await asyncio.to_thread(work)


@contextlib.contextmanager
def _explained() -> Iterator[None]:
    try:
        yield
    except service.ValidationFailed as exc:
        raise api_error(
            422,
            "validation_failed",
            "The request has problems.",
            problems=[problem.model_dump() for problem in exc.problems],
        ) from None
    except PublishError as exc:
        extra: dict[str, Any] = {}
        if exc.publication_id is not None:
            extra["publication_id"] = exc.publication_id
        raise api_error(_STATUS.get(exc.code, 409), exc.code, exc.message, **extra) from None


@router.post("/test")
async def test_connection() -> TestOut:
    def test() -> str:
        try:
            connection.test()
        except PublishError as exc:
            return exc.code
        return "ok"

    code = await _ask_postiz(test)
    return TestOut(ok=code == "ok", code=code)


@router.get("/channels")
async def channels() -> list[ChannelOut]:
    return [ChannelOut.of(channel) for channel in await _ask_postiz(service.channels)]


@router.post("/suggest")
async def suggest(payload: SuggestIn) -> SuggestOut:
    if payload.provider not in PROVIDERS:
        raise api_error(422, "channel_unsupported", "This platform is not supported.")
    clip = await asyncio.to_thread(store.get_clip, payload.clip_id)
    if clip is None:
        raise api_error(404, "not_found", "Clip not found.")
    suggestion = await _read(lambda: suggestions.for_clip(clip, payload.provider))
    return SuggestOut(**vars(suggestion))


@router.get("/texts/{clip_id}/{platform}")
async def get_texts(clip_id: str, platform: str) -> TextsOut:
    return TextsOut.model_validate(await _read(lambda: by_hand.texts(clip_id, platform)))


@router.put("/texts/{clip_id}/{platform}")
async def save_texts(clip_id: str, platform: str, payload: TextsIn) -> TextsOut:
    save = partial(by_hand.save_texts, clip_id, platform, payload.title, payload.content)
    return TextsOut.model_validate(await _read(save))


@router.delete("/texts/{clip_id}/{platform}")
async def forget_texts(clip_id: str, platform: str) -> TextsOut:
    return TextsOut.model_validate(await _read(lambda: by_hand.forget_texts(clip_id, platform)))


@router.post("/by-hand", status_code=201)
async def record_by_hand(payload: ByHandIn) -> PublicationOut:
    """The user posted the clip on the website or in the app of the platform."""
    _stored(payload.posted_at)
    record = partial(by_hand.record, payload.clip_id, payload.platform, payload.posted_at)
    return PublicationOut.of(await _read(record))


@router.post("/validate")
async def validate(payload: PublishRequest) -> ProblemsOut:
    return ProblemsOut(
        problems=await _ask_postiz(lambda: find_problems(payload, service.channels())),
    )


@router.post("", status_code=202)
async def publish(payload: PublishRequest) -> list[PublicationOut]:
    publications = await _ask_postiz(lambda: service.publish(payload))
    return [PublicationOut.of(publication) for publication in publications]


@router.get("/calendar")
async def calendar(
    start: AwareDatetime | None = Query(default=None, alias="from"),
    end: AwareDatetime | None = Query(default=None, alias="to"),
    refresh: bool = False,
) -> list[PublicationOut]:
    since, until = _stored(start), _stored(end)
    if refresh:
        with _explained():
            # Shielded: one browser that gives up must not stop it for the others.
            await asyncio.shield(asyncio.wrap_future(_refresh.start()))
    return await _read(lambda: _with_changes(service.calendar(since, until)))


@router.get("/{publication_id}")
async def get_publication(publication_id: str) -> PublicationOut:
    return (await _read(lambda: _with_changes([service.get(publication_id)])))[0]


@router.post("/{publication_id}/retry")
async def retry(publication_id: str, payload: RetryIn | None = None) -> PublicationOut:
    accept = payload.accept if payload else []
    return PublicationOut.of(await _ask_postiz(lambda: service.retry(publication_id, accept)))


@router.delete("/{publication_id}", status_code=204)
async def delete(publication_id: str, local_only: bool = False) -> None:
    run = _read if local_only else _ask_postiz
    try:
        await run(lambda: service.remove(publication_id, local_only=local_only))
    except HTTPException as exc:
        detail: Any = exc.detail
        if detail["code"] == "already_published":
            now = await _read(lambda: service.get(publication_id))
            detail["publication"] = PublicationOut.of(now).model_dump()
        raise


def _stored(moment: AwareDatetime | None) -> str | None:
    """A time in the form the database compares with."""
    if moment is None:
        return None
    try:
        return moment.astimezone(UTC).isoformat(timespec="seconds")
    except OverflowError:
        raise api_error(422, "invalid_request", "This date is out of range.") from None
