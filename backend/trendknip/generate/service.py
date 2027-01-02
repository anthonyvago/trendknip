"""Makes videos and pictures of styles one by one.

It survives both computers going away for a while.

The other computer does the work. This thread sends a job, asks now and then how it is
going, and fetches the result. What was sent is in the database before it is sent, so after
a restart the app goes on with the same job instead of starting it a second time.
"""

from __future__ import annotations

import logging
import secrets
import sqlite3
import threading
import time
import traceback
import uuid
from collections.abc import Callable
from dataclasses import replace
from typing import Any, Literal

from .. import config, db
from ..db import generate_store, styles_store
from ..db.generate_store import Generation
from ..db.models import utcnow
from ..errors import JobCancelled, JobError, describe, is_disk_full
from ..importers import ImportFailed
from ..importers.files import check_space, staging_folder
from ..pipeline import ffmpeg
from . import project, style_writer, styles, workflow
from .comfyui import ComfyError, ComfyUI, RemoteJob
from .workflow import Part

log = logging.getLogger(__name__)

POLL_S = 2.0
#: How long the other computer may be silent once it has the job. It can be starting again,
#: or too busy to answer.
PATIENCE_S = 10 * 60.0
#: After an unexpected error of our own, such as a full disk under the database.
RETRY_S = 5.0
STOP_WAIT_S = 5.0

#: What is happening to the one that is being made.
Stage = Literal["thinking", "sending", "waiting", "working", "silent", "fetching"]

#: After these, the video can still be there, so trying again first looks for it.
_MAY_STILL_BE_THERE = ("comfyui_unreachable", "comfyui_odd", "disk_full", "internal")


class _Stopping(Exception):
    """The app closes. The job goes on at the next start."""


class NotPossible(RuntimeError):
    """The video is not in a state for this."""


class Generator:
    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._wake = threading.Event()
        self._stop = threading.Event()
        #: For everything below, and for changing the status of a video that is not active.
        self._lock = threading.Lock()
        self._active: str | None = None
        self._stage: Stage = "sending"
        self._cancelled = False

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._work, name="generate", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(STOP_WAIT_S)
            self._thread = None

    # -- for the API -------------------------------------------------------

    def add_video(
        self,
        style: styles.Style,
        prompt: str,
        *,
        ratio: workflow.Ratio,
        seconds: int,
        quality: workflow.Quality,
    ) -> Generation:
        if not style.look:
            raise NotPossible("The AI is still working on this style.")
        return self._add("video", style, prompt, ratio, seconds, quality)

    def add_pictures(self, style: styles.Style, idea: str = "") -> Generation:
        """Have the examples of a style made. The earlier ones stay until these are there."""
        with self._lock:
            for earlier in generate_store.list_all():
                if earlier.kind == "pictures" and earlier.style_id == style.id:
                    if earlier.status in ("queued", "running"):
                        raise NotPossible("The pictures are already being made.")
                    generate_store.delete(earlier.id)
            return self._add("pictures", style, idea, "1:1", 0, "full")

    def _add(
        self,
        kind: Literal["video", "pictures"],
        style: styles.Style,
        prompt: str,
        ratio: workflow.Ratio,
        seconds: int,
        quality: workflow.Quality,
    ) -> Generation:
        # JavaScript cannot hold larger numbers exactly.
        seed = secrets.randbelow(2**53)
        new = generate_store.add(
            Generation(kind, style.id, style.look, prompt, ratio, seconds, quality, seed)
        )
        self._wake.set()
        return new

    def remove_style(self, style_id: str) -> None:
        with self._lock:
            made = [
                item
                for item in generate_store.list_all()
                if item.kind == "pictures" and item.style_id == style_id
            ]
            if any(item.status in ("queued", "running") for item in made):
                raise NotPossible("Its pictures are being made.")
            for item in made:
                generate_store.delete(item.id)
            styles_store.delete(style_id)
        styles.remove_pictures(style_id)

    def stage_of(self, generation_id: str) -> Stage | None:
        with self._lock:
            return self._stage if self._active == generation_id else None

    def cancel(self, generation_id: str) -> None:
        with self._lock:
            found = generate_store.get(generation_id)
            if found is None or found.status not in ("queued", "running"):
                raise NotPossible("It has already ended.")
            if self._active == generation_id:
                self._cancelled = True
                self._wake.set()
            else:
                self._end(generation_id, "cancelled")

    def retry(self, generation_id: str) -> None:
        with self._lock:
            found = generate_store.get(generation_id)
            if found is None or found.status not in ("failed", "cancelled"):
                raise NotPossible("It has not stopped.")
            keep = found.error_code in _MAY_STILL_BE_THERE
            generate_store.update(
                generation_id,
                status="queued",
                error_code=None,
                finished_at=None,
                started_at=found.started_at if keep else None,
                server=found.server if keep else None,
                remote_id=found.remote_id if keep else None,
            )
        self._wake.set()

    def remove(self, generation_id: str) -> None:
        """Forget one that came to nothing. A finished one goes away with its project."""
        with self._lock:
            found = generate_store.get(generation_id)
            if found is None or found.status not in ("failed", "cancelled"):
                raise NotPossible("It is being made, or it is a project.")
            generate_store.delete(generation_id)

    # -- in the thread -----------------------------------------------------

    def _work(self) -> None:
        try:
            while not self._stop.is_set():
                self._wake.clear()
                try:
                    found = self._take()
                    if found is not None:
                        self._make_and_record(found)
                        continue
                except sqlite3.Error as exc:
                    log.error("Creating videos tries again soon: %s", describe(exc))
                    self._stop.wait(RETRY_S)
                    continue
                self._wake.wait()
        finally:
            db.reset_connections()

    def _take(self) -> Generation | None:
        with self._lock:
            found = generate_store.next_to_make()
            self._active = found.id if found else None
            self._stage = "sending"
            self._cancelled = False
            return found

    def _make_and_record(self, generation: Generation) -> None:
        error: str | None = None
        try:
            self._make(generation)
        except _Stopping:
            return
        except (JobCancelled, ffmpeg.Cancelled):
            if self._stop.is_set():
                return
            log.info("Creating a video was cancelled.")
            with self._lock:
                self._end(generation.id, "cancelled")
                self._active = None
            if generation.kind == "video":
                project.discard(generation)
            return
        except Exception as exc:
            error = _code(exc)
            log.error("Creating a video failed (%s): %s", error, describe(exc))
            if error == "internal":
                log.error("%s", "".join(traceback.format_tb(exc.__traceback__)))
        with self._lock:
            if error:
                self._end(generation.id, "failed", error)
            self._active = None

    def _end(
        self, generation_id: str, status: Literal["failed", "cancelled"], error: str | None = None
    ) -> None:
        generate_store.update(generation_id, status=status, error_code=error, finished_at=utcnow())

    def _make(self, generation: Generation) -> None:
        server = generation.server or config.load().generate.comfyui_url
        if not server:
            raise ComfyError("comfyui_not_set", "There is no address of ComfyUI.")
        if not generation.look:
            generation = self._write_style(generation)
        with ComfyUI(server) as comfy:
            try:
                generation, job = self._find_or_send(comfy, generation, server)
                job = self._wait(comfy, generation, job)
            except (JobCancelled, ComfyError) as exc:
                if not self._cancelled:
                    raise
                # Read again: it can have been sent just now.
                sent = generate_store.get(generation.id)
                if sent and (remote_id := sent.remote_id):
                    _quietly(lambda: comfy.cancel(remote_id))
                raise JobCancelled("Cancelled.") from exc
            self._set_stage("fetching")
            if generation.kind == "video":
                self._fetch_video(comfy, generation, job)
            else:
                self._fetch_pictures(comfy, generation, job)
            # Another program on that computer, such as Ollama, may want the memory.
            if generate_store.next_to_make() is None:
                _quietly(comfy.free)

    def _write_style(self, generation: Generation) -> Generation:
        """Let the AI turn the idea of the user into a style, or else use the idea itself."""
        self._set_stage("thinking")
        try:
            written = style_writer.write(generation.prompt, config.load(), cancelled=self._must_end)
            styles_store.update(generation.style_id, name=written.name, look=written.look)
            look = written.look
        except JobCancelled:
            self._check()
            raise
        except Exception as exc:
            log.warning("The AI did not write a style: %s", describe(exc))
            look = generation.prompt
            styles_store.update(generation.style_id, look=look, written_by="failed")
        generate_store.update(generation.id, look=look)
        self._set_stage("sending")
        return replace(generation, look=look)

    def _work_for(self, generation: Generation, files: dict[Part, str]) -> dict[str, Any]:
        if generation.kind == "pictures":
            return workflow.build_pictures(
                generation.look, styles.SUBJECTS, seed=generation.seed, files=files
            )
        return workflow.build(
            workflow.in_style(generation.look, generation.prompt),
            ratio=generation.ratio,
            seconds=generation.seconds,
            quality=generation.quality,
            seed=generation.seed,
            files=files,
        )

    def _find_or_send(
        self, comfy: ComfyUI, generation: Generation, server: str
    ) -> tuple[Generation, RemoteJob | None]:
        if generation.remote_id:
            if generation.status == "running":  # waiting for it has the patience
                return generation, None
            # Whether it arrived is not known, or it may be finished by now.
            job = comfy.job(generation.remote_id)
            if job is not None and job.state not in ("failed", "cancelled"):
                generate_store.update(generation.id, status="running")
                return generation, job
        files = comfy.files()
        self._check()
        sent = replace(generation, server=server, remote_id=str(uuid.uuid4()))
        generate_store.update(generation.id, server=sent.server, remote_id=sent.remote_id)
        assert sent.remote_id
        comfy.submit(self._work_for(sent, files), sent.remote_id)
        generate_store.update(generation.id, status="running")
        return sent, None

    def _wait(self, comfy: ComfyUI, generation: Generation, job: RemoteJob | None) -> RemoteJob:
        assert generation.remote_id
        started = generation.started_at is not None
        heard = time.monotonic()
        while True:
            self._check()
            if job is None:
                try:
                    job = comfy.job(generation.remote_id)
                except ComfyError:
                    if time.monotonic() - heard > PATIENCE_S:
                        raise
                    self._set_stage("silent")
                    self._pause()
                    continue
                if job is None:
                    raise ComfyError("comfyui_lost", "ComfyUI no longer knows the job.")
            heard = time.monotonic()
            if job.state == "failed":
                raise ComfyError(job.error_code or "comfyui_failed", "ComfyUI failed.")
            if job.state == "cancelled":
                raise ComfyError("comfyui_stopped", "Somebody stopped the job in ComfyUI.")
            if job.state == "done":
                return job
            self._set_stage("working" if job.state == "working" else "waiting")
            if job.state == "working" and not started:
                generate_store.update(generation.id, started_at=utcnow())
                started = True
            job = None
            self._pause()

    def _fetch_pictures(self, comfy: ComfyUI, generation: Generation, job: RemoteJob) -> None:
        with staging_folder() as folder:
            found = []
            for number in range(1, len(styles.SUBJECTS) + 1):
                file = job.files.get(workflow.picture_node(number))
                if file is None:
                    raise ComfyError("comfyui_no_video", "A picture is missing.")
                target = folder / f"{number}.png"
                comfy.download(file, target, cancelled=self._must_end)
                found.append(target)
            self._check()
            styles.keep_pictures(generation.style_id, generation.id, found)
        # The pictures themselves say enough.
        generate_store.delete(generation.id)

    def _fetch_video(self, comfy: ComfyUI, generation: Generation, job: RemoteJob) -> None:
        file = job.files.get(workflow.SAVE)
        if file is None:
            raise ComfyError("comfyui_no_video", "The job has no video.")
        with staging_folder() as folder:
            check_space(folder, 0)
            video = folder / "video.mp4"
            comfy.download(file, video, cancelled=self._must_end)
            self._check()
            source = project.make(generation, video, cancelled=self._must_end)
            generate_store.update(
                generation.id, status="done", source_id=source.id, finished_at=utcnow()
            )

    def _set_stage(self, stage: Stage) -> None:
        with self._lock:
            self._stage = stage

    def _must_end(self) -> bool:
        return self._cancelled or self._stop.is_set()

    def _check(self) -> None:
        if self._stop.is_set():
            raise _Stopping
        if self._cancelled:
            raise JobCancelled("Cancelled.")

    def _pause(self) -> None:
        """Until it is time to ask again, or the user wants something."""
        self._wake.wait(POLL_S)
        self._wake.clear()


def _quietly(call: Callable[[], None]) -> None:
    """For what is only polite: the other computer may be gone."""
    try:
        call()
    except ComfyError as exc:
        log.warning("ComfyUI did not answer a last request: %s", describe(exc))


def _code(exc: Exception) -> str:
    if isinstance(exc, ffmpeg.FFmpegError):
        return "disk_full" if exc.disk_full else "comfyui_no_video"
    if is_disk_full(exc):
        return "disk_full"
    if isinstance(exc, ImportFailed) and exc.code != "disk_full":
        return "comfyui_no_video"  # a file that is no usable video
    return exc.code if isinstance(exc, JobError) else "internal"


#: Process-wide.
generator = Generator()
