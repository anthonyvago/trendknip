"""Files that are either complete or absent."""

from __future__ import annotations

import contextlib
import os
import shutil
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

TEMPORARY_PREFIX = ".tmp-"

#: Windows refuses to replace a file that another program, such as a virus
#: scanner, has open for a moment.
_REPLACE_ATTEMPTS = 20
_REPLACE_WAIT_S = 0.05


@contextlib.contextmanager
def atomic_path(destination: Path) -> Iterator[Path]:
    """Yield a temporary path that becomes ``destination`` once the block succeeds.

    Stages resume by looking at which files exist, so a half-written file must
    never carry the final name. The temporary name is unique: after a hard kill,
    an ffmpeg that is still running keeps writing to its own file. The extension
    stays, because ffmpeg picks the format from it.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(
        f"{TEMPORARY_PREFIX}{uuid.uuid4().hex[:8]}-{destination.name}"
    )
    try:
        yield temporary
        _flush(temporary)
        replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def _flush(file: Path) -> None:
    """Wait until the content is on the disk.

    Without this a power cut can leave an empty file under the final name.
    """
    with file.open("r+b") as handle:
        os.fsync(handle.fileno())


def replace(source: Path, destination: Path) -> None:
    """``os.replace`` for a file or folder that a virus scanner may still be reading."""
    for attempt in range(1, _REPLACE_ATTEMPTS + 1):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt == _REPLACE_ATTEMPTS:
                raise
            time.sleep(_REPLACE_WAIT_S)


def remove_folder(folder: Path) -> None:
    """Remove a folder with everything in it, as far as possible.

    Windows can hold the files of a program for a moment after it was stopped.
    """
    for _ in range(_REPLACE_ATTEMPTS):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(_REPLACE_WAIT_S)


def write_text(destination: Path, text: str) -> None:
    with atomic_path(destination) as temporary:
        temporary.write_text(text, encoding="utf-8")


def remove_temporary(folder: Path) -> None:
    """Remove what a killed process left behind."""
    for leftover in folder.rglob(f"{TEMPORARY_PREFIX}*"):
        with contextlib.suppress(OSError):
            leftover.unlink()
