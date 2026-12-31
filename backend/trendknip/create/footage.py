"""The library of the user's own footage, such as recorded gameplay.

The files stay where the user keeps them: they are large, and a copy would take the same
space again. Only what a browser sends is kept here, because it has no other place.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import files, paths
from ..db import footage_store
from ..db.footage_store import Footage
from ..db.models import new_id
from ..importers.base import ImportFailed
from ..importers.files import ACCEPTED_FORMATS, check_space, check_suffix
from ..pipeline import ffmpeg
from ..pipeline.captions import clean_text

MAX_FILES = 200
#: Shorter than this there is nothing to choose from.
SHORTEST_S = 3.0


def folder() -> Path:
    return paths.root() / "footage"


def add(path: Path, filename: str | None = None, *, owned: bool = False) -> Footage:
    """Add a file. Raises :class:`ImportFailed` with a code from docs/API.md."""
    try:
        if not path.is_absolute():
            raise ValueError("not a full path")
        path = path.resolve(strict=True)
        if not path.is_file():
            raise ValueError("not a file")
    except (OSError, ValueError) as exc:
        raise ImportFailed("file_missing", "The file does not exist.") from exc
    filename = clean_text(filename or path.name)[:200] or path.name
    check_suffix(filename)
    known = footage_store.list_all()
    if len(known) >= MAX_FILES and str(path) not in {footage.path for footage in known}:
        raise ImportFailed("too_much_footage", f"There are {MAX_FILES} files already.")
    info = check(path)
    assert info.width and info.height
    if info.duration_s < SHORTEST_S:
        raise ImportFailed("footage_too_short", "The video is too short.")
    return footage_store.add(
        Footage(
            path=str(path),
            filename=filename,
            owned=owned,
            size_bytes=path.stat().st_size,
            duration_s=info.duration_s,
            width=info.width,
            height=info.height,
        )
    )


def check(path: Path) -> ffmpeg.MediaInfo:
    """Look inside. A playlist or another file in disguise is refused."""
    try:
        info = ffmpeg.probe(path, formats=ACCEPTED_FORMATS)
    except ffmpeg.FFmpegError as exc:
        raise ImportFailed("unreadable_media", "This is not a video the app can read.") from exc
    if not info.has_video:
        raise ImportFailed("no_picture", "The file has no picture.")
    if info.duration_s <= 0 or not (info.width and info.height):
        raise ImportFailed("unreadable_media", "The file has no length or picture size.")
    return info


def keep(received: Path, filename: str) -> Footage:
    """Keep a file that a browser sent. ``received`` is moved."""
    suffix = check_suffix(filename)
    folder().mkdir(parents=True, exist_ok=True)
    target = folder() / f"{new_id()}{suffix}"
    files.replace(received, target)
    try:
        return add(target, filename, owned=True)
    except Exception:
        target.unlink(missing_ok=True)
        raise


def room_for(size: int) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    check_space(folder(), size)


def remove(footage_id: str) -> None:
    """Forget a file. The file of the user itself stays."""
    footage = footage_store.get(footage_id)
    if footage is None:
        return
    footage_store.remove(footage_id)
    if footage.owned and paths.is_inside(Path(footage.path), folder()):
        Path(footage.path).unlink(missing_ok=True)


def remove_leftovers() -> None:
    """Uploads that were cut off, or whose record is gone."""
    known = {footage.path for footage in footage_store.list_all()}
    for file in folder().glob("*"):
        if str(file) not in known:
            if file.is_dir():
                shutil.rmtree(file, ignore_errors=True)
            else:
                file.unlink(missing_ok=True)
