"""The user's own footage for videos from a prompt (docs/API.md)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..create import footage
from ..db import footage_store
from ..db.footage_store import Footage
from ..db.models import new_id
from ..errors import is_disk_full
from ..importers.base import ImportFailed
from ..threads import imports, run_in
from .errors import api_error, disk_full
from .schemas import PathIn
from .uploads import receive_file

router = APIRouter(prefix="/api/create/footage", tags=["create"])


class FootageOut(BaseModel):
    id: str
    filename: str
    duration_s: float
    size_bytes: int
    #: The file is not where it was.
    missing: bool


def _out(item: Footage) -> FootageOut:
    return FootageOut(
        id=item.id,
        filename=item.filename,
        duration_s=item.duration_s,
        size_bytes=item.size_bytes,
        missing=not Path(item.path).is_file(),
    )


@router.get("")
async def list_footage() -> list[FootageOut]:
    return await asyncio.to_thread(lambda: [_out(item) for item in footage_store.list_all()])


@router.post("", status_code=201)
async def add_footage(payload: PathIn) -> FootageOut:
    """Use a file where it is. It is not copied."""
    return await _work(lambda: _out(footage.add(Path(payload.path))))


@router.post("/upload", status_code=201)
async def upload_footage(request: Request) -> FootageOut:
    """The same for a browser, which has no paths. This one is kept by the app."""
    size = request.headers.get("content-length", "")
    room = int(size) if size.isdigit() else 0
    await _work(lambda: footage.room_for(room))
    received = footage.folder() / f"{new_id()}.part"
    try:
        name = await receive_file(request, received)
        return await _work(lambda: _out(footage.keep(received, name)))
    except OSError as exc:
        if is_disk_full(exc):
            raise disk_full(None) from exc
        raise
    finally:
        await asyncio.to_thread(received.unlink, missing_ok=True)


@router.delete("/{footage_id}", status_code=204)
async def remove_footage(footage_id: str) -> None:
    """Forget it. The file of the user stays."""
    await asyncio.to_thread(footage.remove, footage_id)


async def _work[T](work: Callable[[], T]) -> T:
    try:
        return await run_in(imports, work)
    except ImportFailed as exc:
        raise _refused(exc) from exc


def _refused(exc: ImportFailed) -> HTTPException:
    if exc.code == "disk_full":
        return disk_full(exc.space)
    return api_error(404 if exc.code == "file_missing" else 422, exc.code, str(exc))
