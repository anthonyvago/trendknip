"""Files that are either complete or absent."""

from __future__ import annotations

import contextlib
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

TEMPORARY_PREFIX = ".tmp-"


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
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def write_text(destination: Path, text: str) -> None:
    with atomic_path(destination) as temporary, temporary.open("w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        # Without this a power cut can leave an empty file under the final name.
        os.fsync(handle.fileno())


def remove_temporary(folder: Path) -> None:
    """Remove what a killed process left behind."""
    for leftover in folder.rglob(f"{TEMPORARY_PREFIX}*"):
        with contextlib.suppress(OSError):
            leftover.unlink()
