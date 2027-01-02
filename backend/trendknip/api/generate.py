"""Creating videos from a text, and styles for them (SPECIFICATION.md, 7.6)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .. import config
from ..db import generate_store, store, styles_store
from ..db.generate_store import Generation
from ..db.models import JobStatus
from ..db.styles_store import OwnStyle, WrittenBy
from ..generate import style_writer, styles, workflow
from ..generate.comfyui import ComfyError, ComfyUI
from ..generate.service import NotPossible, Stage, generator
from ..pipeline.captions import clean_text
from ..security import Security
from .errors import api_error
from .media import thumbnail_url
from .schemas import SourceOut

router = APIRouter(prefix="/api/generate", tags=["generate"])


def _not_empty(text: str) -> str:
    if not clean_text(text):
        raise ValueError("This is empty.")
    return text.strip()


class GenerateIn(BaseModel):
    style_id: str = Field(max_length=40)
    prompt: str = Field(max_length=2000)
    ratio: workflow.Ratio = "9:16"
    seconds: int = Field(default=5, ge=workflow.MIN_SECONDS, le=workflow.MAX_SECONDS)
    quality: workflow.Quality = "draft"

    _says_something = field_validator("prompt")(_not_empty)


class StyleIn(BaseModel):
    idea: str = Field(max_length=500)
    #: Let the AI that chooses highlights turn the idea into a style.
    use_ai: bool

    _says_something = field_validator("idea")(_not_empty)


class StylePatchIn(BaseModel):
    name: str | None = Field(default=None, max_length=style_writer.MAX_NAME)
    look: str | None = Field(default=None, max_length=style_writer.MAX_LOOK)

    _says_something = field_validator("name", "look")(_not_empty)


class GenerationOut(BaseModel):
    id: str
    style_id: str
    prompt: str
    ratio: workflow.Ratio
    seconds: int
    quality: workflow.Quality
    status: JobStatus
    #: Only for the one that is being made.
    stage: Stage | None
    error_code: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None
    #: The project, once it is done.
    job_id: str | None
    thumbnail_url: str | None


class StyleOut(BaseModel):
    id: str
    fixed: bool
    #: None for a fixed style: the interface has those names, and drawings to go with them.
    name: str | None
    idea: str | None
    look: str
    written_by: WrittenBy | None
    #: Made by the user's own model. Empty when there are none.
    pictures: list[str]
    #: Pictures that are being made, or that failed.
    work: GenerationOut | None


class TestOut(BaseModel):
    ok: bool
    #: "ok" or an error code.
    code: str
    version: str | None = None
    device: str | None = None
    missing: list[str] = Field(default_factory=list)


@router.get("")
async def list_generations(request: Request) -> list[GenerationOut]:
    return await asyncio.to_thread(
        lambda: [
            _out(found, request) for found in generate_store.list_all() if found.kind == "video"
        ]
    )


@router.post("", status_code=201)
async def create(payload: GenerateIn, request: Request) -> GenerationOut:
    def add() -> GenerationOut:
        _check_address()
        wishes = payload.model_dump(exclude={"style_id"})
        return _out(generator.add_video(_style(payload.style_id), **wishes), request)

    return await _change(add)


@router.get("/styles")
async def list_styles(request: Request) -> list[StyleOut]:
    """The fixed ones first."""
    return await asyncio.to_thread(
        lambda: [
            *(_style_out(style_id, None, request) for style_id in styles.FIXED),
            *(_style_out(own.id, own, request) for own in styles_store.list_all()),
        ]
    )


@router.post("/styles", status_code=201)
async def create_style(payload: StyleIn, request: Request) -> StyleOut:
    """Make a style of an idea, and have its pictures made."""

    def create_it() -> StyleOut:
        _check_address()
        if payload.use_ai and not style_writer.is_available(config.load()):
            raise api_error(409, "style_ai_not_ready", "There is no AI that may be asked.")
        own = styles_store.add(
            OwnStyle(
                name=clean_text(payload.idea)[: style_writer.MAX_NAME].strip(),
                idea=payload.idea,
                look="" if payload.use_ai else payload.idea,
                written_by="ai" if payload.use_ai else "user",
            )
        )
        generator.add_pictures(styles.Style(own.id, own.look), own.idea)
        return _style_out(own.id, own, request)

    return await _change(create_it)


@router.patch("/styles/{style_id}")
async def change_style(style_id: str, payload: StylePatchIn, request: Request) -> StyleOut:
    def change() -> StyleOut:
        own = _own_style(style_id)
        if not own.look:
            raise NotPossible("The AI is still working on this style.")
        changes = payload.model_dump(exclude_none=True)
        if changes.get("look") not in (None, own.look):
            changes["written_by"] = "user"
        if changes:
            styles_store.update(style_id, **changes)
        return _style_out(style_id, _own_style(style_id), request)

    return await _change(change)


@router.delete("/styles/{style_id}", status_code=204)
async def delete_style(style_id: str) -> None:
    def delete() -> None:
        _own_style(style_id)
        generator.remove_style(style_id)

    await _change(delete)


@router.post("/styles/{style_id}/pictures", status_code=201)
async def make_pictures(style_id: str, request: Request) -> StyleOut:
    """Have the examples made by the user's own model, also for a fixed style."""

    def make() -> StyleOut:
        _check_address()
        style = _style(style_id)
        own = styles_store.get(style_id)
        generator.add_pictures(style, own.idea if own else "")
        return _style_out(style_id, own, request)

    return await _change(make)


@router.delete("/styles/{style_id}/pictures", status_code=204)
async def remove_pictures(style_id: str) -> None:
    """Show the drawings of a fixed style again."""
    await _change(lambda: styles.remove_pictures(_style(style_id).id))


@router.post("/test")
async def test_connection() -> TestOut:
    def check() -> TestOut:
        server = config.load().generate.comfyui_url
        if not server:
            return TestOut(ok=False, code="comfyui_not_set")
        try:
            with ComfyUI(server, testing=True) as comfy:
                found = comfy.check()
        except ComfyError as exc:
            return TestOut(ok=False, code=exc.code)
        code = "comfyui_files_missing" if found.missing else "ok"
        return TestOut(
            ok=not found.missing,
            code=code,
            version=found.version,
            device=found.device,
            missing=found.missing,
        )

    return await asyncio.to_thread(check)


@router.post("/{generation_id}/cancel", status_code=204)
async def cancel(generation_id: str) -> None:
    await _change_one(generator.cancel, generation_id)


@router.post("/{generation_id}/retry", status_code=204)
async def retry(generation_id: str) -> None:
    await _change_one(generator.retry, generation_id)


@router.delete("/{generation_id}", status_code=204)
async def remove(generation_id: str) -> None:
    await _change_one(generator.remove, generation_id)


async def _change_one(change: Callable[[str], None], generation_id: str) -> None:
    def run() -> None:
        if generate_store.get(generation_id) is None:
            raise api_error(404, "not_found", "There is no such video.")
        change(generation_id)

    await _change(run)


async def _change[T](change: Callable[[], T]) -> T:
    def run() -> T:
        try:
            return change()
        except NotPossible as exc:
            raise api_error(409, "generation_changed", str(exc)) from exc

    return await asyncio.to_thread(run)


def _check_address() -> None:
    if not config.load().generate.comfyui_url:
        raise api_error(409, "comfyui_not_set", "There is no address of ComfyUI.")


def _style(style_id: str) -> styles.Style:
    style = styles.find(style_id)
    if style is None:
        raise api_error(404, "not_found", "There is no such style.")
    return style


def _own_style(style_id: str) -> OwnStyle:
    own = styles_store.get(style_id)
    if own is None:
        raise api_error(404, "not_found", "There is no such style.")
    return own


def _style_out(style_id: str, own: OwnStyle | None, request: Request) -> StyleOut:
    security: Security = request.app.state.security
    work = next(
        (
            item
            for item in generate_store.list_all()
            if item.kind == "pictures" and item.style_id == style_id
        ),
        None,
    )
    return StyleOut(
        id=style_id,
        fixed=own is None,
        name=own.name if own else None,
        idea=own.idea if own else None,
        look=own.look if own else styles.FIXED[style_id],
        written_by=own.written_by if own else None,
        pictures=[
            security.sign(f"/media/style/{style_id}/{file.stem}")
            for file in styles.pictures(style_id)
        ],
        work=_out(work, request) if work else None,
    )


def _out(found: Generation, request: Request) -> GenerationOut:
    jobs = store.list_jobs_for_source(found.source_id) if found.source_id else []
    source = store.get_source(found.source_id) if found.source_id else None
    return GenerationOut(
        id=found.id,
        style_id=found.style_id,
        prompt=found.prompt,
        ratio=found.ratio,
        seconds=found.seconds,
        quality=found.quality,
        status=found.status,
        stage=generator.stage_of(found.id),
        error_code=found.error_code,
        created_at=found.created_at,
        started_at=found.started_at,
        finished_at=found.finished_at,
        job_id=jobs[-1].id if jobs else None,
        thumbnail_url=thumbnail_url(request.app.state.security, SourceOut.of(source))
        if source
        else None,
    )
