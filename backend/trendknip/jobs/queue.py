"""In-process job queue.

One video is processed at a time, FIFO. That's a deliberate constraint rather
than a limitation: transcription and face detection each want the whole
computer, and running two jobs at once makes both slower than running them in
sequence.

The queue is durable because it lives in SQLite — a crash mid-job leaves the row
as ``running``, and startup requeues it so the resumable stages pick up where
they left off. A job that was running at two crashes is not started again: it may
well be the cause.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
import threading
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..db import store
from ..db.models import Job, JobStatus, utcnow
from ..errors import JobCancelled, JobError, is_disk_full
from ..pipeline import ffmpeg
from ..pipeline.runner import PipelineRunner, ProgressEvent
from .events import Event, broker

log = logging.getLogger(__name__)

#: How long closing the app waits for a job to put its work down. ffmpeg and
#: downloads stop within a second. Whisper may take longer, and is cut off.
STOP_WAIT_S = 3.0

#: After this many crashes a job fails instead of continuing.
MAX_CRASHES = 2

#: Pause before trying the database again, which fails while the disk is full.
RETRY_S = 2.0


@dataclass
class QueueStatus:
    running_job_id: str | None
    queued: int


class JobQueue:
    """Runs queued jobs one at a time.

    Everything here runs on the event loop, except the pipeline itself. The small
    database calls on the loop are deliberate: between picking a job and marking
    it as running, nothing else may happen to it.
    """

    def __init__(self) -> None:
        self._task: asyncio.Task[None] | None = None
        # Created in start(), not here: an asyncio.Event belongs to one event
        # loop, and this object lives as long as the process.
        self._wakeup: asyncio.Event | None = None
        self._running_job_id: str | None = None
        self._cancel_requested = False
        #: The work is over, but how it ended is not in the database yet.
        self._ending = False
        self._stopping = False

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        """Start the worker.

        Only once the app can be used: if a job brings the process down right
        away, the user must still be able to see and delete it.
        """
        self._stopping = False
        self._wakeup = asyncio.Event()
        self._task = asyncio.create_task(self._work(), name="trendknip-job-queue")

    async def stop(self) -> None:
        """Interrupt the running job, which resumes at the next start."""
        self._stopping = True
        self.notify()
        if self._task is not None:
            await asyncio.wait({self._task}, timeout=STOP_WAIT_S)
            cut_off = None if self._ending else self._running_job_id
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
            if cut_off is not None:
                # Whisper is still busy. Closing the app does not count as a crash.
                self._save(cut_off, status="cancelled" if self._cancel_requested else "queued")
        self._wakeup = None

    def notify(self) -> None:
        """Wake the worker — call after enqueuing a job.

        A no-op when the worker isn't running, so enqueuing still works in a
        process started without one.
        """
        if self._wakeup is not None:
            self._wakeup.set()

    # -- control -----------------------------------------------------------

    def cancel(self, job_id: str) -> bool:
        """Request cancellation. Returns False if there is nothing to cancel."""
        job = store.get_job(job_id)
        if job is None or job.status not in ("queued", "running"):
            return False
        if job_id != self._running_job_id:
            store.update_job(job_id, status="cancelled", finished_at=utcnow())
            broker.publish(Event("cancelled", job_id))
        elif self._ending:
            return False
        else:
            self._cancel_requested = True  # the worker finishes the job
        return True

    def status(self) -> QueueStatus:
        return QueueStatus(
            running_job_id=self._running_job_id,
            queued=len(store.list_jobs(limit=1000, status="queued")),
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
                job = store.next_queued_job()
                if job is None:
                    wakeup.clear()
                    await wakeup.wait()
                else:
                    await self._run(job)
            except Exception as exc:
                # Mostly a full disk. The queue has to outlive that.
                log.error("The job queue tries again soon (%s).", _describe(exc)[1])
                await asyncio.sleep(RETRY_S)

    def _requeue_after_crash(self) -> None:
        """Deal with jobs that were running when the app stopped without warning."""
        for job in store.list_jobs(limit=1000, status="running"):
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

    async def _run(self, job: Job) -> None:
        store.update_job(
            job.id,
            status="running",
            started_at=utcnow(),
            finished_at=None,
            error=None,
            error_code=None,
        )
        self._running_job_id = job.id
        self._cancel_requested = False
        log.info("Starting job %s.", job.id)
        try:
            await self._finish(job.id, await _in_daemon_thread(lambda: self._run_pipeline(job)))
        finally:
            self._running_job_id = None
            self._ending = False

    async def _finish(self, job_id: str, exc: BaseException | None) -> None:
        """Record how a job ended and tell whoever is watching."""
        self._ending = True
        error: dict[str, str] = {}
        status: JobStatus
        if exc is None:
            status = "done"
        elif not isinstance(exc, JobCancelled):
            status = "failed"
            code, message = _describe(exc)
            error = {"error_code": code, "error": message}
            log.error("Job %s failed (%s): %s", job_id, code, message)
            if code == "internal":
                # Only the places: the message can quote the transcript.
                log.error("%s", "".join(traceback.format_tb(exc.__traceback__)))
        elif self._cancel_requested:
            status = "cancelled"
        else:
            status = "queued"

        saved = self._save(job_id, status=status, **error)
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

    def _run_pipeline(self, job: Job) -> None:
        source = store.get_source(job.source_id)
        if source is None:
            raise JobError("media_missing", "The source is gone.")
        PipelineRunner(
            job,
            source,
            on_progress=lambda event: broker.publish(_progress(job.id, event)),
            cancelled=lambda: self._cancel_requested or self._stopping,
        ).run()


def _progress(job_id: str, event: ProgressEvent) -> Event:
    return Event(
        "progress",
        job_id,
        {
            "stage": event.stage.value,
            "stage_progress": round(event.stage_progress, 4),
            "overall": round(event.overall, 4),
            "detail": event.detail,
        },
    )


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
