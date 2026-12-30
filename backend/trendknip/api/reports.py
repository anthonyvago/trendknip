"""Save an error report on request. Nothing is ever sent (SPECIFICATION.md, 13.3)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter

from .. import reports
from ..customise.files import write_atomic
from .customise import PathIn, check_destination
from .errors import api_error

router = APIRouter(prefix="/api", tags=["reports"])


@router.post("/reports", status_code=204)
async def save_report(payload: PathIn) -> None:
    path = Path(payload.path)
    check_destination(path, reports.SUFFIX)

    def save() -> None:
        try:
            write_atomic(path, reports.build())
        except OSError as exc:
            raise api_error(422, "cannot_write", type(exc).__name__) from exc

    await asyncio.to_thread(save)
