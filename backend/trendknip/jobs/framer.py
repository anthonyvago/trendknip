"""Looks for the faces in new clips ahead of time (SPECIFICATION.md, 5.6).

A project opens as soon as its clips exist. Whoever opens or exports a clip gets its framing
right then, see ``pipeline/framing.py``. This does the rest in the background, in the lane of
the work that wants the whole computer. Nothing depends on it, so it may stop at any moment.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import db, paths
from ..db import store
from ..db.models import Clip, Job, Source
from ..errors import JobCancelled, describe
from ..pipeline import editing, ffmpeg, framing
from ..pipeline.framing_turns import Urgency
from ..pipeline.transcript import Transcript
from .lanes import FRAMING, Lanes

log = logging.getLogger(__name__)

#: How long closing the app, or deleting a project, waits for a clip to be put down.
STOP_WAIT_S = 3.0

#: The name of this work in the lanes, before the id of the job.
PREFIX = "framing:"


@dataclass(eq=False)
class _Work:
    job_id: str
    total: int = 0
    done: int = 0
    stop: threading.Event = field(default_factory=threading.Event)
    ended: threading.Event = field(default_factory=threading.Event)


@dataclass(frozen=True)
class _Workspace:
    root: Path


class Framer:
    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._work: list[_Work] = []
        self._stopping = False
        self._thread: threading.Thread | None = None
        self._lanes = Lanes()

    # -- lifecycle ---------------------------------------------------------

    def start(self, lanes: Lanes) -> None:
        """Go on with what was not finished when the app stopped."""
        self._lanes = lanes
        self._stopping = False
        for job in reversed(store.list_unframed()):
            self.add(job)
        self._thread = threading.Thread(target=self._run, name="framer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self._changed:
            self._stopping = True
            for work in self._work:
                work.stop.set()
            self._changed.notify_all()
        if self._thread is not None:
            self._thread.join(STOP_WAIT_S)
            self._thread = None
        self._work.clear()

    # -- control -----------------------------------------------------------

    def add(self, job: Job) -> None:
        """Frame the clips of a job that has just finished."""
        work = _Work(job.id, total=len(_waiting(job)))
        if not work.total:
            store.update_job(job.id, framed=True)
            return
        with self._changed:
            self._work.append(work)
            # Before the job gives up its turn, so no other video slips in between.
            self._lanes.join(PREFIX + job.id)
            self._lanes.expect(PREFIX + job.id)
            self._changed.notify_all()

    def forget(self, job_ids: list[str]) -> None:
        """Stop working on a project that is about to be deleted."""
        with self._changed:
            going = [work for work in self._work if work.job_id in job_ids]
            for work in going:
                work.stop.set()
            self._changed.notify_all()
        for work in going:
            work.ended.wait(STOP_WAIT_S)

    def progress(self, job_id: str) -> tuple[int, int] | None:
        """How many clips of a job are ready, and of how many."""
        with self._changed:
            work = next((work for work in self._work if work.job_id == job_id), None)
            return (work.done, work.total) if work else None

    def is_working(self) -> bool:
        with self._changed:
            return bool(self._work)

    # -- worker ------------------------------------------------------------

    def _run(self) -> None:
        while True:
            with self._changed:
                while not self._work and not self._stopping:
                    self._changed.wait()
                if self._stopping:
                    return
                work = self._work[0]
            try:
                self._frame_all(work)
            except (ffmpeg.Cancelled, JobCancelled):
                pass
            except Exception as exc:
                # Opening or exporting a clip tries again, and says what is wrong.
                log.warning("Framing ahead of time stopped (%s).", describe(exc))
            finally:
                self._lanes.leave(PREFIX + work.job_id)
                with self._changed:
                    if work in self._work:
                        self._work.remove(work)
                work.ended.set()
                db.reset_connections()

    def _frame_all(self, work: _Work) -> None:
        job = store.get_job(work.job_id)
        if job is None:
            return
        while _waiting(job):
            with self._lanes.enter(PREFIX + job.id, FRAMING, cancelled=work.stop.is_set):
                # Again: the wait can have been long, and the user was not.
                waiting = _waiting(job)
                work.done = max(work.done, work.total - len(waiting))
                if not waiting:
                    break
                clip, source = waiting[0]
                try:
                    warning = self._frame(clip, source, job, work.stop.is_set)
                except ffmpeg.Cancelled:
                    if work.stop.is_set():
                        raise
                    continue  # it gave way to a clip that somebody needs now
            if warning or not framing.has_crop_path(clip, source, job):
                # The same for every clip, such as a model that cannot be downloaded, or it
                # could not be kept, mostly because the disk is full.
                break
        if not work.stop.is_set():
            store.update_job(job.id, framed=True)

    @staticmethod
    def _frame(clip: Clip, source: Source, job: Job, cancelled: Callable[[], bool]) -> str | None:
        edit = editing.edit_for(clip, job)
        return framing.crop_path_for(
            clip,
            source,
            Transcript.load(editing.transcript_file(job.id)),
            ratio=edit.ratio,
            framing=edit.framing,
            workspace=_Workspace(paths.job_work_dir(job.id)),
            cancelled=cancelled,
            urgency=Urgency.AHEAD,
        ).warning


def _waiting(job: Job) -> list[tuple[Clip, Source]]:
    """The clips that still need it, as they are now: the user can already have changed them."""
    source = store.get_source(job.source_id)
    if source is None or source.file_state != "present" or not Path(source.path).is_file():
        return []
    return [
        (clip, source)
        for clip in store.list_clips(job.id)
        if clip.status != "discarded" and not framing.has_crop_path(clip, source, job)
    ]


#: Process-wide.
framer = Framer()
