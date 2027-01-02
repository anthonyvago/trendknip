"""Looks, characters, and the examples a look is made from (SPECIFICATION.md, 8.9)."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .. import disk, paths
from ..config import load as load_settings
from ..create.inspiration import finding, reader
from ..create.look import Character, Look
from ..db import look_store
from ..db.look_store import Inspiration
from ..db.models import new_id
from ..errors import JobError, is_disk_full
from ..importers.files import check_space, new_staging_folder
from ..providers import ProviderError, build_provider, needs_notice
from ..security import Security
from .errors import api_error, disk_full
from .uploads import receive_file

router = APIRouter(tags=["look"])


class ExampleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str | None = Field(default=None, max_length=5000)
    path: str | None = Field(default=None, max_length=5000)
    text: str | None = Field(default=None, max_length=200_000)
    #: None: when the user agreed to that before. False: never.
    pictures_to_ai: bool | None = None

    @model_validator(mode="after")
    def _one(self) -> ExampleIn:
        if sum(value is not None for value in (self.url, self.path, self.text)) != 1:
            raise ValueError("Give one of url, path, and text.")
        return self


class InspirationOut(BaseModel):
    id: str
    kind: str
    name: str
    url: str | None
    status: str
    error_code: str | None
    limited: bool
    seen_by_ai: bool
    thumbnails: list[str]
    #: The official player around a video of YouTube, to watch it and make a screenshot.
    embed_url: str | None

    @classmethod
    def of(cls, item: Inspiration, security: Security) -> InspirationOut:
        shown = reader.pictures_of(item.id) if item.status == "ready" else []
        video = reader.youtube_id(item)
        return cls(
            **item.model_dump(exclude={"finding", "created_at"}),
            thumbnails=[
                security.sign(f"/media/inspiration/{item.id}/{index}")
                for index in range(len(shown))
            ],
            embed_url=security.sign(f"/media/embed/{video}") if video else None,
        )


class LookIn(BaseModel):
    inspirations: Annotated[list[str], Field(min_length=1, max_length=10)]


class LookOut(BaseModel):
    look: Look
    characters: list[Character]


# --------------------------------------------------------------------------
# Examples
# --------------------------------------------------------------------------


@router.post("/api/create/inspiration", status_code=201)
async def add_example(payload: ExampleIn, request: Request) -> InspirationOut:
    example = reader.Example(
        file=Path(payload.path) if payload.path else None, url=payload.url, text=payload.text
    )
    to_ai = payload.text is None and await _may_show(payload.pictures_to_ai)
    return await _start(example, to_ai, request)


@router.post("/api/create/inspiration/upload", status_code=201)
async def upload_example(request: Request, pictures_to_ai: bool | None = None) -> InspirationOut:
    """The same for a file that was dropped or pasted. It is removed after reading."""
    to_ai = await _may_show(pictures_to_ai)
    size = request.headers.get("content-length", "")
    expected = int(size) if size.isdigit() else 0
    # Not removed at the end of this answer: reading comes after it, and then cleans up.
    folder = await asyncio.to_thread(new_staging_folder)
    started = None
    try:
        try:
            check_space(folder, expected)
            received = folder / "upload"
            given = await receive_file(request, received)
        except OSError as exc:
            if is_disk_full(exc):
                raise disk_full(disk.space_for(paths.media_dir(), expected)) from exc
            raise
        except JobError as exc:
            raise disk_full(exc.space) from exc
        name = given.replace("\\", "/").rsplit("/", 1)[-1]
        file = received.rename(folder / f"example{Path(name).suffix.lower()[:10]}")
        example = reader.Example(file=file, name=name or None, owned=True)
        started = await _start(example, to_ai, request)
        return started
    finally:
        if started is None:
            await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)


async def _start(example: reader.Example, to_ai: bool, request: Request) -> InspirationOut:
    try:
        item = await reader.start(example, pictures_to_ai=to_ai)
    except JobError as exc:
        status = 404 if exc.code == "file_missing" else 422
        raise api_error(status, exc.code, str(exc)) from exc
    return InspirationOut.of(item, request.app.state.security)


async def _may_show(wanted: bool | None) -> bool:
    """Whether the chosen AI gets to see the pictures. Asks the user first when needed."""
    settings = await asyncio.to_thread(load_settings)
    if wanted is False or settings.active_provider == "quick":
        return False
    if not needs_notice(settings, about="pictures"):
        return True
    try:
        provider = build_provider(settings.active_provider, settings)
        provider.check_ready()
        if not await provider.can_see():
            return False
    except ProviderError:
        return False  # the look does not depend on it
    raise api_error(
        409,
        "ai_notice_required",
        "The user has not been told that pictures go to this service.",
        provider=settings.active_provider,
        server=settings.receiver(settings.active_provider),
        about="pictures",
    )


@router.get("/api/create/inspiration/{item_id}")
async def get_example(item_id: str, request: Request) -> InspirationOut:
    return InspirationOut.of(await _find(item_id), request.app.state.security)


@router.delete("/api/create/inspiration/{item_id}", status_code=204)
async def remove_example(item_id: str) -> Response:
    await reader.remove((await _find(item_id)).id)
    return Response(status_code=204)


@router.get("/media/inspiration/{item_id}/{index}")
async def example_picture(item_id: str, index: int) -> FileResponse:
    shown = await asyncio.to_thread(reader.pictures_of, item_id)
    if not 0 <= index < len(shown):
        raise api_error(404, "media_missing", "There is no such picture.")
    return FileResponse(shown[index], media_type="image/jpeg")


async def _find(item_id: str) -> Inspiration:
    item = await asyncio.to_thread(look_store.get_inspiration, item_id)
    if item is None:
        raise api_error(404, "not_found", "There is no such example.")
    return item


@router.post("/api/create/look")
async def look_from(payload: LookIn) -> LookOut:
    """One look out of examples, without saving it."""
    items = [await _find(item_id) for item_id in payload.inspirations]
    if any(item.status == "reading" for item in items):
        raise api_error(409, "not_ready", "An example is still being read.")
    made, characters = await asyncio.to_thread(
        finding.combine, [item.finding for item in items if item.finding]
    )
    return LookOut(look=made, characters=characters)


# --------------------------------------------------------------------------
# My looks and my characters
# --------------------------------------------------------------------------

#: More than anybody keeps apart, and a limit for a mistake in a program.
MAX_SAVED = 200


@router.post("/api/create/figure")
async def figure(character: Character) -> Response:
    def draw() -> bytes:
        # Loads the library for drawing, which the server does not need at its start.
        from ..create.pictures.drawing.portrait import portrait

        return portrait(character)

    return Response(await asyncio.to_thread(draw), media_type="image/png")


@router.get("/api/create/looks")
async def list_looks() -> list[Look]:
    return await asyncio.to_thread(look_store.list_looks)


@router.post("/api/create/looks", status_code=201)
async def add_look(look: Look) -> Look:
    await _check_room("looks")
    return await asyncio.to_thread(look_store.save_look, look.model_copy(update={"id": new_id()}))


@router.put("/api/create/looks/{look_id}")
async def change_look(look_id: str, look: Look) -> Look:
    await _check_saved("looks", look_id)
    return await asyncio.to_thread(look_store.save_look, look.model_copy(update={"id": look_id}))


@router.delete("/api/create/looks/{look_id}", status_code=204)
async def remove_look(look_id: str) -> Response:
    await asyncio.to_thread(look_store.delete, "looks", look_id)
    return Response(status_code=204)


@router.get("/api/create/characters")
async def list_characters() -> list[Character]:
    return await asyncio.to_thread(look_store.list_characters)


@router.post("/api/create/characters", status_code=201)
async def add_character(character: Character) -> Character:
    await _check_room("characters")
    saved = character.model_copy(update={"id": new_id()})
    return await asyncio.to_thread(look_store.save_character, saved)


@router.put("/api/create/characters/{character_id}")
async def change_character(character_id: str, character: Character) -> Character:
    await _check_saved("characters", character_id)
    saved = character.model_copy(update={"id": character_id})
    return await asyncio.to_thread(look_store.save_character, saved)


@router.delete("/api/create/characters/{character_id}", status_code=204)
async def remove_character(character_id: str) -> Response:
    await asyncio.to_thread(look_store.delete, "characters", character_id)
    return Response(status_code=204)


async def _check_saved(table: Literal["looks", "characters"], item_id: str) -> None:
    if not await asyncio.to_thread(look_store.exists, table, item_id):
        raise api_error(404, "not_found", "This was removed.")


async def _check_room(table: Literal["looks", "characters"]) -> None:
    if await asyncio.to_thread(look_store.count, table) >= MAX_SAVED:
        raise api_error(422, "too_many_saved", f"At most {MAX_SAVED} can be saved.")
