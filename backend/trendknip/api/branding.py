"""The logo of the user (docs/API.md, "Your own look")."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import config, logo
from ..errors import describe
from ..security import Security
from .errors import api_error
from .schemas import PathIn

router = APIRouter(tags=["branding"])


class LogoOut(BaseModel):
    id: str
    width: int
    height: int
    #: Signed.
    url: str


def _out(file: config.LogoFile, request: Request) -> LogoOut:
    security: Security = request.app.state.security
    return LogoOut(**file.model_dump(), url=security.sign(f"/media/logo/{file.id}"))


@router.get("/api/branding/logo")
async def get_logo(request: Request) -> LogoOut | None:
    def read() -> config.LogoFile | None:
        file = config.load().branding.logo
        return file if file and logo.file_of(file.id) else None

    file = await asyncio.to_thread(read)
    return _out(file, request) if file else None


@router.post("/api/branding/logo", status_code=201)
async def set_logo(payload: PathIn, request: Request) -> LogoOut:
    path = Path(payload.path)

    def store() -> config.LogoFile:
        if not path.is_absolute() or not path.is_file():
            raise api_error(404, "file_missing", "The file does not exist.")
        try:
            return logo.store(path)
        except logo.BadLogo as exc:
            raise api_error(422, exc.code, str(exc)) from exc
        except OSError as exc:
            raise api_error(422, "cannot_read", describe(exc)) from exc

    return _out(await asyncio.to_thread(store), request)


@router.delete("/api/branding/logo", status_code=204)
async def delete_logo() -> None:
    await asyncio.to_thread(logo.remove)


@router.get("/media/logo/{logo_id}")
async def logo_picture(logo_id: str) -> FileResponse:
    file = await asyncio.to_thread(logo.file_of, logo_id)
    if file is None:
        raise api_error(404, "media_missing", "The logo is gone.")
    return FileResponse(file, media_type="image/png")
