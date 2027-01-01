"""Remove at start-up what can no longer be reached.

A crash between copying a video and storing its record leaves a copy that the interface
does not show. The same happens on Windows when a video is removed while the player has
the file open.
"""

from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from . import paths
from .create import footage
from .create.pictures import ai, ai_video, stock
from .create.voices import design
from .db import creation_store, store
from .files import remove_temporary
from .importers.files import STAGING_PREFIX

log = logging.getLogger(__name__)

#: What ``new_id`` makes. Folders with any other name are not ours to remove.
_ID = re.compile(r"[0-9a-f]{16}")


def remove_leftovers() -> None:
    """Call only while nothing is being imported or analysed."""
    for folder in paths.media_dir().glob(f"{STAGING_PREFIX}*"):
        _remove(folder)
    _remove_unknown(paths.media_dir(), store.list_source_ids())
    _remove_unknown(paths.work_dir(), store.list_job_ids())
    _remove_unknown(paths.creations_dir(), creation_store.list_ids())
    remove_temporary(paths.media_dir())
    footage.remove_leftovers()
    stock.clean_up()
    ai.clean_up()
    ai_video.clean_up()
    design.clean_up()


def _remove_unknown(parent: Path, known: set[str]) -> None:
    for folder in parent.iterdir():
        if _ID.fullmatch(folder.name) and folder.name not in known:
            log.info("Removing %s, which belongs to nothing.", folder.name)
            _remove(folder)


def _remove(folder: Path) -> None:
    # Never through a link, which could lead to files of the user.
    if folder.is_dir() and not folder.is_symlink():
        shutil.rmtree(folder, ignore_errors=True)
