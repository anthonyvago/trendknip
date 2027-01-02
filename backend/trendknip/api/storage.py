"""How much disk space the app uses."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from fastapi import APIRouter

from .. import paths
from ..db import store
from .schemas import StorageOut

router = APIRouter(prefix="/api", tags=["storage"])


@router.get("/storage")
async def storage() -> StorageOut:
    return await asyncio.to_thread(_measure)


def _measure() -> StorageOut:
    # Exports can also be in a folder of the user, next to files that are not ours.
    elsewhere = {
        path
        for path in (Path(export.path) for export in store.list_all_exports())
        if not paths.is_inside(path, paths.exports_dir()) and path.is_file()
    }
    return StorageOut(
        root=str(paths.root()),
        free_bytes=shutil.disk_usage(paths.root()).free,
        media_bytes=_size(paths.media_dir()),
        work_bytes=_size(paths.work_dir()) + _size(paths.creations_dir()),
        exports_bytes=_size(paths.exports_dir()) + sum(p.stat().st_size for p in elsewhere),
        models_bytes=_size(paths.models_dir()),
    )


def _size(folder: Path) -> int:
    total = 0
    for parent, _, files in folder.walk():
        for name in files:
            try:
                total += (parent / name).lstat().st_size
            except FileNotFoundError:  # removed while counting
                continue
    return total
