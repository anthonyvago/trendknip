"""Bring one file into the media folder, safely.

Work happens in a folder of its own that is renamed at the end. A source therefore
either has a complete, checked file or none.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

from .. import disk, paths
from ..db.models import new_id
from ..errors import describe, is_disk_full
from ..pipeline import ffmpeg
from .base import ImportFailed, ProgressFn

ACCEPTED_SUFFIXES = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".mp3", ".wav", ".m4a")

#: ffmpeg's names for the formats above. Anything else is refused, whatever it is called.
ACCEPTED_FORMATS = ("mov", "mp4", "m4a", "matroska", "webm", "mp3", "wav")

STAGING_PREFIX = "incoming-"
CHUNK_BYTES = 8 * 1024 * 1024

#: Space to leave free, because the analysis needs some too.


def new_staging_folder() -> Path:
    """For who removes it later. After a crash, the clean-up at the start does."""
    folder = paths.media_dir() / f"{STAGING_PREFIX}{new_id()}"
    folder.mkdir(parents=True)
    return folder


@contextlib.contextmanager
def staging_folder() -> Iterator[Path]:
    """A folder on the same drive as the media folder, removed afterwards."""
    folder = new_staging_folder()
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check_suffix(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ACCEPTED_SUFFIXES:
        raise ImportFailed("unsupported_format", f"{suffix or 'No suffix'} is not supported.")
    return suffix


def check_space(folder: Path, size: int) -> None:
    if space := disk.missing(folder, size):
        raise ImportFailed("disk_full", "There is not enough free disk space for this file.", space)


def store_media(
    original: Path, source_id: str, *, owned: bool, progress: ProgressFn
) -> ffmpeg.MediaInfo:
    """Copy or move ``original`` to the folder of a source and check that it is usable."""
    if not original.is_absolute():
        raise ImportFailed("unreadable_media", "The path must be a full path.")
    try:
        # A link leads to a file elsewhere, which can change or disappear. Copy that file.
        original = original.resolve(strict=True)
        usable = original.is_file()
    except (OSError, ValueError) as exc:  # ValueError: a null character in the path
        raise ImportFailed("unreadable_media", "The file does not exist.") from exc
    if not usable:
        raise ImportFailed("unreadable_media", "This is not a file.")
    suffix = check_suffix(original.name)
    original_size = original.stat().st_size

    with staging_folder() as staging:
        staged = staging / f"source{suffix}"
        try:
            if owned:
                os.replace(original, staged)
            else:
                _copy(original, staged, progress)
            info = check_media(staged)
            info.path = _install(staged, paths.source_media_dir(source_id))
        except OSError as exc:
            if is_disk_full(exc):
                space = disk.space_for(staging, original_size)
                raise ImportFailed("disk_full", "The disk is full.", space) from exc
            raise ImportFailed(
                "unreadable_media", f"Could not copy the file ({describe(exc)})."
            ) from exc
    progress(1.0)
    return info


def check_media(file: Path) -> ffmpeg.MediaInfo:
    try:
        info = ffmpeg.probe(file, formats=ACCEPTED_FORMATS)
        if info.has_audio and info.duration_s <= 0:
            _add_duration(file, info)
            info = ffmpeg.probe(file, formats=ACCEPTED_FORMATS)
    except ffmpeg.FFmpegError as exc:
        if exc.disk_full:
            space = disk.space_for(file.parent, file.stat().st_size)
            raise ImportFailed("disk_full", str(exc), space) from exc
        raise ImportFailed("unreadable_media", str(exc)) from exc
    if not info.has_audio:
        raise ImportFailed("no_audio", "The file has no sound, so there is no speech to analyse.")
    if info.duration_s <= 0 or (info.has_video and not (info.width and info.height)):
        raise ImportFailed("unreadable_media", "The file has no length or picture size.")
    return info


def _add_duration(file: Path, info: ffmpeg.MediaInfo) -> None:
    """Write a recording again without changing its content.

    Browsers and streaming programs write the length only when they finish properly,
    or never. Copying the packets to a new file adds it, and an index for seeking.
    """
    check_space(file.parent, file.stat().st_size)
    complete = file.with_name(f"complete{file.suffix}")
    picture = ["-map", ffmpeg.MAIN_PICTURE] if info.has_video else []
    sound = ["-map", f"0:{info.audio_index}"]
    ffmpeg.run(["-i", str(file), *picture, *sound, "-c", "copy", str(complete)])
    complete.replace(file)


def _copy(original: Path, target: Path, progress: ProgressFn) -> None:
    if _clone(original, target):
        return
    size = original.stat().st_size
    check_space(target.parent, size)
    copied = 0
    with original.open("rb") as reader, target.open("wb") as writer:
        # Not past the size that was checked, for a file that is still being recorded.
        while chunk := reader.read(min(CHUNK_BYTES, size - copied)):
            writer.write(chunk)
            copied += len(chunk)
            progress(min(1.0, copied / size))


def _clone(original: Path, target: Path) -> bool:
    """Let APFS share the data between both files: instant, and it takes no space."""
    if sys.platform != "darwin":
        return False
    if ctypes.CDLL(None).clonefile(os.fsencode(original), os.fsencode(target), 0) != 0:
        return False
    # A clone is also locked or read-only like the original, and then cannot be moved.
    os.chflags(target, 0)
    target.chmod(0o644)
    return True


def _install(staged: Path, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("source.*"):
        old.unlink(missing_ok=True)
    return staged.replace(folder / staged.name)
