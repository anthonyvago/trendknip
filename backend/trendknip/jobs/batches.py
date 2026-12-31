"""All approved clips of a project in one go.

A batch is nothing more than a shared name on ordinary export tasks. They run one after
another in the usual queue, so a clip that fails does not stop the next one.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .. import paths
from ..config import ExportSettings
from ..db import store
from ..db.models import Clip, new_id
from ..pipeline import editing, pauses
from ..pipeline.export import expected_bytes
from .exports import ACTIVE, ExportTask, Look, exports, is_current

APPROVED = ("kept", "exported")


class NotEnoughSpace(RuntimeError):
    def __init__(self, needed: int, free: int) -> None:
        super().__init__("There is not enough free disk space for these clips.")
        self.needed = needed
        self.free = free


def start(job_id: str) -> tuple[list[ExportTask], int]:
    """Export what is approved and has no matching file yet.

    Returns the tasks and how many clips were skipped. Raises :class:`NotEnoughSpace`
    before anything starts, and what ``exports.submit`` raises.
    """
    approved = [clip for clip in store.list_clips(job_id) if clip.status in APPROVED]
    waiting = [clip for clip in approved if not _has_current_file(clip)]
    look = Look.now()
    _check_space(waiting, look.settings.export)
    batch = new_id()
    tasks = [exports.submit(clip, batch=batch, look=look) for clip in waiting]
    return tasks, len(approved) - len(waiting)


def cancel(batch: str) -> list[ExportTask]:
    tasks = [task for task in exports.tasks() if task.batch == batch]
    # The last one first: otherwise the next one starts before it is cancelled.
    for task in reversed(tasks):
        if task.status in ACTIVE:
            exports.cancel(task.id)
    return tasks


def _length_of(clip: Clip) -> float:
    """In seconds, without the pauses that are cut out."""
    edit = editing.edit_for(clip, store.get_job(clip.job_id))
    return pauses.timeline_of(clip, edit).duration_s


def _has_current_file(clip: Clip) -> bool:
    edit = editing.edit_for(clip, store.get_job(clip.job_id))
    # Only the latest, which is the one the editor talks about.
    latest = next(iter(store.list_exports(clip.id)), None)
    return latest is not None and Path(latest.path).is_file() and is_current(latest, clip, edit)


def _check_space(clips: list[Clip], settings: ExportSettings) -> None:
    """All finished files have to fit, and the work folder holds one clip at a time."""
    if not clips:
        return
    sizes = [expected_bytes(_length_of(clip)) for clip in clips]
    folder = Path(settings.directory) if settings.directory else paths.root()
    places = [(paths.work_dir(), max(sizes))]
    if folder.is_dir():  # every export reports a missing drive itself
        places.append((folder, sum(sizes)))

    # Two folders on one drive share the space there.
    needed: dict[int, int] = {}
    free: dict[int, int] = {}
    for place, size in places:
        drive = place.stat().st_dev
        needed[drive] = needed.get(drive, 0) + size
        free[drive] = shutil.disk_usage(place).free
    for drive, size in needed.items():
        if free[drive] < size:
            raise NotEnoughSpace(size, free[drive])
