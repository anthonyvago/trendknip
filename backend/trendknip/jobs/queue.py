"""In-process job queue.

Several videos are processed next to each other. Every job goes through its stages in
order, in a thread of its own, and waits before each stage for a place in a lane
(``lanes.py``). So a video can download while another one is transcribed, but work that
wants the whole computer still happens one at a time.

The queue is durable because it lives in SQLite. A job is ``running`` while it works, and
``queued`` with the stage it waits for in ``current_stage`` otherwise. A crash leaves the
rows as ``running``, and startup requeues them so the resumable stages pick up where they
left off.

Which of several jobs caused a crash is not known, so each of them becomes a suspect.
A suspect works without other jobs next to it, apart from downloads. If the app stops
again, there is only one job left to blame, and that one is not started again.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
import sqlite3
import threading
import time
import traceback
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from typing import Any

from .. import db, disk, paths
from ..db import store
from ..db.models import Job, JobStatus, utcnow
from ..errors import JobCancelled, JobError, Space, describe, is_disk_full, is_locked
from ..importers import refusals
from ..pipeline import Stage, ffmpeg, prepare
from ..pipeline.framing_turns import note_crashes
from ..pipeline.runner import PipelineRunner, ProgressEvent
from . import framer
from .events import Event, broker
from .lanes import POLL_S, Lanes, Need

log = logging.getLogger(__name__)

#: How long closing the app waits for a job to put its work down. ffmpeg and
#: downloads stop within a second. Whisper may take longer, and is cut off.
STOP_WAIT_S = 3.0

#: After this many crashes a job fails instead of continuing.
MAX_CRASHES = 2

#: Pause before trying the database again, which fails while the disk is full.
RETRY_S = 2.0

#: In the thread of a job, a write waits this long for another one. Nobody waits for that.
JOB_PATIENCE_MS = 60_000

#: Only this long while the event loop can be waiting for the lock of the job.
SHORT_PATIENCE_MS = 200


@dataclass
class QueueStatus:
    #: Jobs that are doing something now.
    running: list[str]
    #: Jobs that wait for their turn. Without those whose website is left alone: that can
    #: take an hour, and nothing has to wait for it.
    waiting: int


@dataclass(eq=False)
class _Active:
    """A job with a thread, from the moment it may start until its end is saved."""

    job: Job
    #: For the three below, which the event loop and the thread of the job both use.
    lock: threading.Lock = field(default_factory=threading.Lock)
    #: Has a place in a lane. Otherwise it waits, and the database says "queued".
    working: bool = False
    #: Cancelled while it waited. Its end is in the database, and may be out of date by now.
    settled: bool = False
    cancel_requested: bool = False
    #: The work is over, but how it ended is not in the database yet.
    ending: bool = False
    task: asyncio.Task[None] | None = None

    @property
    def id(self) -> str:
        return self.job.id


class JobQueue:
    """Runs jobs next to each other, as far as the lanes allow.

    Everything here runs on the event loop, except the pipeline itself and the methods that
    say so. The small database calls on the loop are deliberate: between picking a job and
    starting it, nothing else may happen to it.
    """

    def __init__(self) -> None:
        self._task: asyncio.Task[None] | None = None
        # Created in start(), not here: an asyncio.Event belongs to one event
        # loop, and this object lives as long as the process.
        self._wakeup: asyncio.Event | None = None
        self._active: dict[str, _Active] = {}
        self._lanes = Lanes()
        self._stopping = False

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        """Start the worker.

        Only once the app can be used: if a job brings the process down right
        away, the user must still be able to see and delete it.
        """
        self._stopping = False
        self._lanes = Lanes()
        self._wakeup = asyncio.Event()
        await asyncio.to_thread(framer.framer.start, self._lanes)
        self._task = asyncio.create_task(self._work(), name="trendknip-job-queue")

    async def stop(self) -> None:
        """Interrupt every job. They resume at the next start."""
        self._stopping = True
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self._wakeup = None
        await asyncio.to_thread(framer.framer.stop)

        active = list(self._active.values())
        tasks = {job.task for job in active if job.task is not None}
        if tasks:
            await asyncio.wait(tasks, timeout=STOP_WAIT_S)
        for job in active:
            if job.task is None or job.task.done():
                continue
            cut_off = not job.ending and not job.settled
            job.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await job.task
            if cut_off:
                # Whisper is still busy. Closing the app does not count as a crash.
                self._save(job.id, status="cancelled" if job.cancel_requested else "queued")
                # Its thread goes on for a moment, and has to stop even if the queue starts again.
                job.cancel_requested = True
        self._active.clear()

    def notify(self) -> None:
        """Wake the worker — call after enqueuing a job.

        A no-op when the worker isn't running, so enqueuing still works in a
        process started without one.
        """
        if self._wakeup is not None:
            self._wakeup.set()

    @property
    def lanes(self) -> Lanes:
        """For other work that wants the same places, such as videos from a prompt."""
        return self._lanes

    # -- control -----------------------------------------------------------

    def cancel(self, job_id: str) -> bool:
        """Request cancellation. Returns False if there is nothing to cancel."""
        active = self._active.get(job_id)
        if active is not None and not active.settled:
            with active.lock:
                if active.ending:
                    return False
                active.cancel_requested = True  # the worker finishes the job
                if active.working:
                    return True
                # It waits, so it is over at once.
                self._cancel_waiting(job_id)
                active.settled = True
                return True
        job = store.get_job(job_id)
        if job is None or job.status not in ("queued", "running"):
            return False
        # Not started yet: the thread of an earlier attempt may still be ending.
        self._cancel_waiting(job_id)
        return True

    def _cancel_waiting(self, job_id: str) -> None:
        store.update_job(job_id, status="cancelled", finished_at=utcnow())
        broker.publish(Event("cancelled", job_id))

    def put_first(self, job_id: str) -> bool:
        """Let a waiting job go before the others. Returns False when it does not wait."""
        active = self._active.get(job_id)
        if active is None or active.settled or active.working or active.ending:
            return False
        if not self._lanes.put_first(job_id):
            return False
        # Also after a restart, before those that were put first earlier.
        number = 1 + max((job.put_first for job in store.list_jobs(status="queued")), default=0)
        store.update_job(job_id, put_first=number)
        return True

    def is_first(self, job_id: str) -> bool:
        return self._lanes.is_first(job_id)

    def line(self, job_id: str) -> tuple[int, str | None] | None:
        """See :meth:`Lanes.line`. The framing of a finished job counts as that job."""
        found = self._lanes.line(job_id)
        return found and (found[0], found[1] and found[1].removeprefix(framer.PREFIX))

    def paused_until(self, job_id: str) -> str | None:
        """The next attempt, for a job whose website refused another video."""
        return refusals.paused_until(self._lanes.website_for(job_id))

    def status(self) -> QueueStatus:
        return QueueStatus(
            running=[job.id for job in self._active.values() if job.working],
            waiting=sum(
                self.paused_until(job.id) is None for job in store.list_jobs(status="queued")
            ),
        )

    # -- worker ------------------------------------------------------------

    async def _work(self) -> None:
        wakeup = self._wakeup
        assert wakeup is not None

        after_crash = True
        while not self._stopping:
            try:
                if after_crash:
                    self._requeue_after_crash()
                    after_crash = False
                # Before looking, so a job that arrives meanwhile is not missed.
                wakeup.clear()
                waiting = [j for j in store.list_jobs(status="queued") if j.id not in self._active]
                waiting.reverse()  # the oldest first, also of those within the same second
                # Suspects before the others, so they are cleared soon.
                waiting.sort(key=lambda job: job.crashes == 0)
                for job in waiting:
                    self._begin(job)
                for job in sorted(waiting, key=lambda job: job.put_first):
                    if job.put_first:
                        self._lanes.put_first(job.id)
                await wakeup.wait()
            except Exception as exc:
                # Mostly a full disk. The queue has to outlive that.
                log.error("The job queue tries again soon (%s).", _describe(exc)[1])
                await asyncio.sleep(RETRY_S)

    def _requeue_after_crash(self) -> None:
        """Deal with jobs that were working when the app stopped without warning.

        Jobs that waited are "queued", so they are never blamed. A download runs in another
        process, so it is only a suspect when nothing else was going on.
        """
        working = store.list_jobs(status="running")
        if note_crashes():
            # The app was looking for faces then, so that is what stopped it.
            for job in working:
                store.update_job(job.id, status="queued")
            return
        others = [job for job in working if job.current_stage != Stage.DOWNLOAD]
        suspects = {job.id for job in others or working}
        for job in working:
            if job.id not in suspects:
                store.update_job(job.id, status="queued")
                continue
            crashes = job.crashes + 1
            if crashes < MAX_CRASHES:
                log.warning("Job %s was running at a crash; it continues.", job.id)
                store.update_job(job.id, status="queued", crashes=crashes)
            else:
                log.error("Job %s was running at %d crashes; giving up.", job.id, crashes)
                store.update_job(
                    job.id,
                    status="failed",
                    crashes=crashes,
                    error_code="crashed",
                    error=f"The app stopped {crashes} times during this job.",
                    finished_at=utcnow(),
                )

    def _begin(self, job: Job) -> None:
        store.update_job(
            job.id,
            started_at=utcnow(),
            finished_at=None,
            error=None,
            error_code=None,
            needed_bytes=None,
            free_bytes=None,
        )
        active = _Active(job)
        self._active[job.id] = active
        self._lanes.join(job.id)
        log.info("Starting job %s.", job.id)
        active.task = asyncio.create_task(self._run(active), name=f"trendknip-job-{job.id}")

    async def _run(self, active: _Active) -> None:
        try:
            await self._finish(active, await _in_daemon_thread(lambda: self._run_pipeline(active)))
        finally:
            self._lanes.leave(active.id)
            if self._active.get(active.id) is active:
                del self._active[active.id]
            # The user may have asked for the same job again while it was ending.
            self.notify()

    async def _finish(self, active: _Active, exc: BaseException | None) -> None:
        """Record how a job ended and tell whoever is watching."""
        with active.lock:
            if active.settled:
                return
            active.ending = True
        job_id = active.id
        error: dict[str, str | int] = {}
        status: JobStatus
        if exc is None:
            status = "done"
        elif not isinstance(exc, JobCancelled):
            status = "failed"
            code, message = _describe(exc)
            error = {"error_code": code, "error": message}
            if code == "disk_full":
                error |= asdict(getattr(exc, "space", None) or _space_for(job_id))
            log.error("Job %s failed (%s): %s", job_id, code, message)
            if code == "internal":
                # Only the places: the message can quote the transcript.
                log.error("%s", "".join(traceback.format_tb(exc.__traceback__)))
        elif active.cancel_requested:
            status = "cancelled"
        else:
            status = "queued"

        saved = self._save(job_id, status=status, **error)
        if saved and status == "done" and (job := store.get_job(job_id)) and not job.framed:
            try:
                await asyncio.to_thread(framer.framer.add, job)
            except Exception as exc:  # The job is done. Each clip is framed when it is needed.
                log.warning("Framing ahead of time does not start (%s).", describe(exc))
        # Also when saving fails: without this the interface waits forever.
        if status != "queued":
            broker.publish(Event(status, job_id, dict(error)))
        log.info("Job %s: %s.", job_id, status)
        while not saved and not self._stopping:
            await asyncio.sleep(RETRY_S)
            saved = self._save(job_id, status=status, **error)

    def _save(self, job_id: str, *, status: JobStatus, **error: Any) -> bool:
        ended: dict[str, Any] = {} if status == "queued" else {"finished_at": utcnow()}
        try:
            store.update_job(
                job_id, status=status, progress=1.0 if status == "done" else None, **error, **ended
            )
        except sqlite3.Error as exc:
            log.error("Job %s could not be saved: %s", job_id, exc)
            return False
        return True

    # -- in the thread of a job --------------------------------------------

    def _run_pipeline(self, active: _Active) -> None:
        job = active.job
        db.set_patience(JOB_PATIENCE_MS)
        try:
            source = store.get_source(job.source_id)
            if source is None:
                raise JobError("media_missing", "The source is gone.")
            PipelineRunner(
                job,
                source,
                on_progress=lambda event: broker.publish(_progress(job.id, event)),
                cancelled=lambda: self._is_cancelled(active),
                enter=lambda stage, need: self._enter(active, stage, need),
            ).run()
        finally:
            if active.settled and store.get_job(job.id) is None:
                # Cancelled and deleted before this thread had made its folder.
                shutil.rmtree(paths.job_work_dir(job.id), ignore_errors=True)
            db.reset_connections()

    def _is_cancelled(self, active: _Active) -> bool:
        return active.cancel_requested or self._stopping

    @contextlib.contextmanager
    def _enter(self, active: _Active, stage: Stage, need: Need) -> Iterator[None]:
        """Wait for the turn of a job, and keep the database true about what it does."""
        lanes = self._lanes

        def wait() -> None:
            self._note(active, "queued", stage)
            broker.publish(Event("waiting", active.id, {"stage": stage.value}))
            if need.source_id:
                # Only now it is known to be waiting, so a file that arrives after this look
                # is not missed.
                source = store.get_source(need.source_id)
                if source is not None and source.file_state == "present":
                    lanes.is_here(need.source_id)
            # A hundred waiting jobs would keep a hundred files open, and some systems
            # allow a program no more than 256.
            db.reset_connections()

        with lanes.enter(
            active.id,
            need,
            # This job was working at a crash, so it has to show that it is not the cause.
            alone=active.job.crashes > 0,
            cancelled=lambda: self._is_cancelled(active),
            on_wait=wait,
        ):
            self._note(active, "running", stage)
            then = stage
            try:
                yield
                if need.source_id:
                    lanes.is_here(need.source_id)
                then = _next(stage)
            finally:
                # Before it gives up its place. A job that is between two steps would
                # otherwise be blamed for a crash of the next one.
                with contextlib.suppress(sqlite3.Error, JobCancelled):
                    self._note(active, "queued", then)

    def _note(self, active: _Active, status: JobStatus, stage: Stage) -> None:
        """Write down whether a job works or waits. Raises when it was cancelled."""
        while True:
            # The same lock as in cancel(): a job never starts after the user stopped it.
            with active.lock:
                if active.settled or (status == "running" and self._is_cancelled(active)):
                    raise JobCancelled("Cancelled between two steps.")
                db.set_patience(SHORT_PATIENCE_MS)
                try:
                    store.update_job(active.id, status=status, current_stage=stage.value)
                    active.working = status == "running"
                    return
                except sqlite3.Error as exc:
                    if not is_locked(exc):
                        raise
                finally:
                    db.set_patience(JOB_PATIENCE_MS)
            # Without the lock, so cancelling still works.
            if self._is_cancelled(active):
                raise JobCancelled("Cancelled while the database was busy.")
            time.sleep(POLL_S)


def _next(stage: Stage) -> Stage:
    stages = list(Stage)
    return stages[min(stages.index(stage) + 1, len(stages) - 1)]


def _progress(job_id: str, event: ProgressEvent) -> Event:
    return Event(
        "progress",
        job_id,
        {
            "stage": event.stage.value,
            "stage_progress": round(event.stage_progress, 4),
            "overall": round(event.overall, 4),
            "detail": event.detail,
            "seconds_left": None if event.seconds_left is None else round(event.seconds_left),
            "thinking": event.thinking,
        },
    )


def _space_for(job_id: str) -> Space:
    """For a disk that filled up on the way: what an analysis writes is mostly its sound."""
    job = store.get_job(job_id)
    source = store.get_source(job.source_id) if job else None
    sound = prepare.AUDIO_BYTES_PER_S * source.duration_s if source else 0
    return disk.space_for(paths.work_dir(), int(sound))


def _describe(exc: BaseException) -> tuple[str, str]:
    """The code for the interface and an English message for the log."""
    if isinstance(exc, JobError):
        return exc.code, str(exc)
    if isinstance(exc, ffmpeg.FFmpegError):
        if "No space left" in exc.stderr:
            return "disk_full", "The disk is full."
        return "ffmpeg_failed", str(exc)
    if isinstance(exc, Exception) and is_disk_full(exc):
        return "disk_full", "The disk is full."
    # The message of an unknown error can quote the transcript.
    return "internal", type(exc).__name__


async def _in_daemon_thread(work: Callable[[], None]) -> BaseException | None:
    """Run ``work`` in a thread that does not keep the process alive.

    ``asyncio.to_thread`` would: closing the app then waits until Whisper is done.
    Returns what ``work`` raised, because a future refuses some exceptions.
    """
    loop = asyncio.get_running_loop()
    finished: asyncio.Future[BaseException | None] = loop.create_future()

    def settle(outcome: BaseException | None) -> None:
        if not finished.done():
            finished.set_result(outcome)

    def run() -> None:
        outcome: BaseException | None = None
        try:
            work()
        except BaseException as exc:
            outcome = exc
        with contextlib.suppress(RuntimeError):  # the loop closed in the meantime
            loop.call_soon_threadsafe(settle, outcome)

    threading.Thread(target=run, name="trendknip-job", daemon=True).start()
    return await finished


#: Process-wide queue.
queue = JobQueue()
