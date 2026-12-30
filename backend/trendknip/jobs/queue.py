"""In-process job queue.

One video is processed at a time, FIFO. That's a deliberate constraint rather
than a limitation: transcription and face detection each want the whole
computer, and running two jobs at once makes both slower than running them in
sequence.

The queue is durable because it lives in SQLite — a crash mid-job leaves the row
as ``running``, and startup requeues it so the resumable stages pick up where
they left off.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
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
        self._stopping = False

    # -- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        """Start the worker and requeue anything left running by a crash."""
        for job in store.list_jobs(limit=1000, status="running"):
            log.info("Requeuing job %s, interrupted by a restart.", job.id)
            store.update_job(job.id, status="queued")
        self._stopping = False
        self._wakeup = asyncio.Event()
        self._task = asyncio.create_task(self._work(), name="trendknip-job-queue")

    async def stop(self) -> None:
        """Interrupt the running job, which resumes at the next start."""
        self._stopping = True
        self.notify()
        if self._task is not None:
            await asyncio.wait({self._task}, timeout=STOP_WAIT_S)
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        if self._running_job_id is not None and self._cancel_requested:
            self._finish(self._running_job_id, "cancelled")
        self._running_job_id = None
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
        if job_id == self._running_job_id:
            self._cancel_requested = True  # the worker finishes the job
        else:
            self._finish(job_id, "cancelled")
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

        while not self._stopping:
            job = store.next_queued_job()
            if job is None:
                wakeup.clear()
                await wakeup.wait()
            else:
                await self._run(job)

    async def _run(self, job: Job) -> None:
        self._running_job_id = job.id
        self._cancel_requested = False
        store.update_job(
            job.id,
            status="running",
            started_at=utcnow(),
            finished_at=None,
            error=None,
            error_code=None,
        )
        log.info("Starting job %s.", job.id)
        try:
            await _in_daemon_thread(lambda: self._run_pipeline(job))
        except JobCancelled:
            if self._cancel_requested:
                self._finish(job.id, "cancelled")
            else:
                store.update_job(job.id, status="queued")
                log.info("Job %s continues at the next start.", job.id)
        except Exception as exc:
            code, message = _describe(exc)
            log.error("Job %s failed (%s): %s", job.id, code, message)
            if code == "internal":
                # Only the places: the message can quote the transcript.
                log.error("%s", "".join(traceback.format_tb(exc.__traceback__)))
            self._finish(job.id, "failed", error_code=code, error=message)
        else:
            store.update_job(job.id, progress=1.0)
            self._finish(job.id, "done")
        self._running_job_id = None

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

    def _finish(self, job_id: str, status: JobStatus, **error: Any) -> None:
        store.update_job(job_id, status=status, finished_at=utcnow(), **error)
        broker.publish(Event(status, job_id, error))
        log.info("Job %s: %s.", job_id, status)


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


def _describe(exc: Exception) -> tuple[str, str]:
    """The code for the interface and an English message for the log."""
    if isinstance(exc, JobError):
        return exc.code, str(exc)
    if isinstance(exc, ffmpeg.FFmpegError):
        if "No space left" in exc.stderr:
            return "disk_full", "The disk is full."
        return "ffmpeg_failed", str(exc)
    if isinstance(exc, OSError) and is_disk_full(exc):
        return "disk_full", "The disk is full."
    # The message of an unknown error can quote the transcript.
    return "internal", type(exc).__name__


async def _in_daemon_thread(work: Callable[[], None]) -> None:
    """Run ``work`` in a thread that does not keep the process alive.

    ``asyncio.to_thread`` would: closing the app then waits until Whisper is done.
    """
    loop = asyncio.get_running_loop()
    finished: asyncio.Future[None] = loop.create_future()

    def settle(error: BaseException | None) -> None:
        if finished.done():
            return
        if error is None:
            finished.set_result(None)
        else:
            finished.set_exception(error)

    def run() -> None:
        error: BaseException | None = None
        try:
            work()
        except BaseException as exc:
            error = exc
        with contextlib.suppress(RuntimeError):  # the loop closed in the meantime
            loop.call_soon_threadsafe(settle, error)

    threading.Thread(target=run, name="trendknip-job", daemon=True).start()
    await finished


#: Process-wide queue.
queue = JobQueue()
