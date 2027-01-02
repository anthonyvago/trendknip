"""Exports in the background, one at a time.

Separate from the analysis queue, so a clip can be exported while the next video is
being analysed. The list lives in memory: a finished export is in the database, and an
export that was interrupted by closing the app is simply started again by the user.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any, Literal

from .. import logo, paths, recordings
from ..config import ExportSettings, Settings, export_folder
from ..config import load as load_settings
from ..db import store
from ..db.models import Clip, ClipEdit, Export, Source, new_id
from ..errors import Space
from ..pipeline import editing, export, ffmpeg, filenames, pauses, safe_area, voice
from ..pipeline.branding import TITLE_START_S, Branding, Logo, LogoLook
from ..pipeline.captions import CaptionStyle, get_style
from ..pipeline.framing import RATIOS, crop_path_for, framing_used
from ..pipeline.transcript import Transcript
from . import traits

log = logging.getLogger(__name__)

Status = Literal["queued", "running", "done", "failed", "cancelled"]
ACTIVE: tuple[Status, ...] = ("queued", "running")

#: Finished tasks to remember, so the interface can still show how they ended.
KEEP_FINISHED = 50

#: Share of the progress bar for finding the faces.
FRAMING_SHARE = 0.1


class MediaMissing(RuntimeError):
    """The source file or the transcript of a clip is gone."""


@dataclass(frozen=True)
class Order:
    """Everything an export depends on, as it was when the user asked for it."""

    clip: Clip
    edit: ClipEdit
    source: Source
    style: CaptionStyle
    settings: ExportSettings
    branding: Branding = Branding()


@dataclass(frozen=True)
class Look:
    """The settings and the logo at one moment, so clips ordered together look the same."""

    settings: Settings
    logo: Logo | None

    @classmethod
    def of(cls, settings: Settings) -> Look:
        return cls(settings, _logo(settings))

    @classmethod
    def now(cls) -> Look:
        return cls.of(load_settings())


@dataclass
class ExportTask:
    order: Order
    id: str = field(default_factory=new_id)
    status: Status = "queued"
    progress: float = 0.0
    error_code: str | None = None
    #: With ``disk_full``: how much room it takes, and how much there was.
    space: Space | None = None
    export: Export | None = None
    #: Part of sending a post, which reports on its own.
    for_post: bool = False
    #: A post waits for the file, also when the user asked for the same export.
    post_waits: bool = False
    #: Exports the user started together, see ``jobs.batches``.
    batch: str | None = None
    cancel_requested: threading.Event = field(default_factory=threading.Event)
    ended: threading.Event = field(default_factory=threading.Event)


@dataclass(frozen=True)
class _Workspace:
    root: Path


class ExportQueue:
    def __init__(self) -> None:
        self._tasks: dict[str, ExportTask] = {}
        self._lock = threading.Lock()
        self._executor: ThreadPoolExecutor | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        shutil.rmtree(_work_root(), ignore_errors=True)  # left behind by a crash
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="export")

    def stop(self) -> None:
        for task in self.tasks():
            self.cancel(task.id)
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None
        self._tasks.clear()

    # -- control -----------------------------------------------------------

    def submit(
        self,
        clip: Clip,
        *,
        for_post: bool = False,
        batch: str | None = None,
        look: Look | None = None,
    ) -> ExportTask:
        """Queue an export of the clip as it is saved now.

        Asking twice for the same thing gives the task that is already waiting.
        """
        order = _order_for(clip, look or Look.now())
        with self._lock:
            for task in self._tasks.values():
                if (
                    task.status in ACTIVE
                    and not task.cancel_requested.is_set()
                    and task.order == order
                ):
                    task.for_post = task.for_post and for_post
                    task.post_waits = task.post_waits or for_post
                    task.batch = batch or task.batch
                    return task
            if self._executor is None:
                raise RuntimeError("The export queue is not running.")
            task = ExportTask(order, for_post=for_post, post_waits=for_post, batch=batch)
            self._tasks[task.id] = task
            self._forget_old()
            self._executor.submit(self._run, task)
        return task

    def tasks(self) -> list[ExportTask]:
        with self._lock:
            return list(self._tasks.values())

    def cancel(self, task_id: str) -> ExportTask | None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is not None:
                self._cancel(task)
        return task

    def cancel_batch(self, batch: str) -> None:
        """Cancel what is not finished yet. An export that a post waits for goes on for
        that post, outside the batch."""
        with self._lock:
            for task in self._tasks.values():
                if task.batch != batch or task.status not in ACTIVE:
                    continue
                if task.post_waits:
                    task.batch, task.for_post = None, True
                else:
                    self._cancel(task)

    @staticmethod
    def _cancel(task: ExportTask) -> None:
        """Only call this while holding the lock."""
        task.cancel_requested.set()
        if task.status == "queued":
            task.status = "cancelled"
            task.ended.set()

    def is_working(self) -> bool:
        return any(task.status in ACTIVE for task in self.tasks())

    def is_busy_with(self, source_id: str) -> bool:
        return any(t.status in ACTIVE and t.order.source.id == source_id for t in self.tasks())

    def _forget_old(self) -> None:
        # A batch that is still going counts what it has finished.
        going = {t.batch for t in self._tasks.values() if t.status in ACTIVE and t.batch}
        finished = [
            t.id for t in self._tasks.values() if t.status not in ACTIVE and t.batch not in going
        ]
        for task_id in finished[:-KEEP_FINISHED]:
            del self._tasks[task_id]

    # -- worker ------------------------------------------------------------

    def _run(self, task: ExportTask) -> None:
        with self._lock:
            if task.status != "queued":
                return
            task.status = "running"
        work_dir = _work_root() / task.id
        try:
            task.export = _render(task, work_dir)
            task.progress = 1.0
            task.status = "done"
        except ffmpeg.Cancelled:
            task.status = "cancelled"
        except export.ExportError as exc:
            log.warning("Export of clip %s failed (%s): %s", task.order.clip.id, exc.code, str(exc))
            task.error_code = exc.code
            task.space = exc.space
            task.status = "failed"
        except Exception:
            log.exception("Export of clip %s failed.", task.order.clip.id)
            task.error_code = "internal"
            task.status = "failed"
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            task.ended.set()


def _work_root() -> Path:
    return paths.work_dir() / "exports"


def _order_for(clip: Clip, look: Look) -> Order:
    job = store.get_job(clip.job_id)
    source = store.get_source(job.source_id) if job else None
    if job is None or source is None or not Path(source.path).is_file():
        raise MediaMissing("The source file of this clip is gone.")
    if not editing.transcript_file(clip.job_id).is_file():
        raise MediaMissing("The transcript of this clip is gone.")
    edit = editing.edit_for(clip, job)
    return Order(
        clip,
        edit,
        source,
        get_style(edit.caption_style),
        look.settings.export,
        branding_for(clip, edit, look),
    )


def branding_for(clip: Clip, edit: ClipEdit, look: Look) -> Branding:
    """The logo and the title that belong in an export of this clip."""
    card = edit.title_card
    return Branding(
        logo=look.logo if _wants_logo(edit, look.settings) else None,
        title="" if card.show == "never" else card.text or clip.title,
        title_s=TITLE_START_S if card.show == "start" else None,
    )


def _wants_logo(edit: ClipEdit, settings: Settings) -> bool:
    return settings.branding.logo_default if edit.logo is None else edit.logo


def _logo(settings: Settings) -> Logo | None:
    look = settings.branding
    if look.logo is None:
        return None
    png = logo.read(look.logo.id)
    if png is None:
        return None
    return Logo(
        id=look.logo.id,
        look=LogoLook(
            width=look.logo.width,
            height=look.logo.height,
            size=look.logo_size,
            margin=look.logo_margin,
            corner=look.logo_corner,
        ),
        opacity=look.logo_opacity,
        png=png,
    )


def _render(task: ExportTask, work_dir: Path) -> Export:
    order = task.order
    clip, edit, source = order.clip, order.edit, order.source
    cancelled = task.cancel_requested.is_set

    transcript = Transcript.load(editing.transcript_file(clip.job_id))
    crop_path = crop_path_for(
        clip,
        source,
        transcript,
        ratio=edit.ratio,
        framing=edit.framing,
        workspace=_Workspace(paths.job_work_dir(clip.job_id)),
        cancelled=cancelled,
    )
    task.progress = FRAMING_SHARE

    def on_progress(fraction: float) -> None:
        task.progress = FRAMING_SHARE + (1 - FRAMING_SHARE) * fraction

    request = export.ExportRequest(
        source=Path(source.path),
        directory=export_folder(order.settings),
        name=_name(order),
        timeline=pauses.timeline_of(clip, edit),
        crop_path=crop_path,
        words=pauses.words_of(transcript, clip, edit),
        style=order.style,
        ratio=edit.ratio,
        caption_position=edit.caption_position,
        branding=order.branding,
        spoken=_spoken(clip, edit),
    )
    if clip.clear_captions:
        style = safe_area.clear_style(
            order.style,
            # As they show, so with the user's own voice and without what is cut out.
            request.captions,
            frame=RATIOS[edit.ratio],
            faces=crop_path.faces,
            title=bool(order.branding.title),
        )
        request = replace(request, style=style)
    path = export.export_clip(
        request,
        work_dir=work_dir,
        settings=order.settings,
        on_progress=on_progress,
        cancelled=cancelled,
    )
    record = Export(
        id=new_id(),
        clip_id=clip.id,
        path=str(path),
        ratio=edit.ratio,
        style=order.style.id,
        size_bytes=path.stat().st_size,
        fingerprint=fingerprint(
            clip,
            replace(edit, framing=framing_used(edit.framing, crop_path)),
            order.style,
            order.settings.loudness_lufs,
            order.branding,
        ),
        traits=traits.of_export(clip, edit, order.branding),
    )
    store.create_export(record)
    _mark_exported(order)
    return record


def _spoken(clip: Clip, edit: ClipEdit) -> list[voice.Spoken]:
    found = []
    for item in voice.place(pauses.timeline_of(clip, edit), edit.voice.parts):
        recording = recordings.get(clip.job_id, item.part.recording)
        sound = recordings.sound_of(clip.job_id, item.part.recording)
        if recording is None or sound is None:
            raise export.ExportError("voice_missing", "A recording of the clip is gone.")
        words = editing.corrected(recording.words, item.part.word_edits)
        found.append(voice.Spoken(item.start_s, item.end_s, sound, words))
    return found


def _mark_exported(order: Order) -> None:
    """Unless the user changed the clip or its status in the meantime: that choice stands."""
    with editing.lock:
        clip = store.get_clip(order.clip.id)
        if clip is None or clip.status != order.clip.status:
            return
        edit = editing.edit_for(clip, store.get_job(clip.job_id))
        loudness = order.settings.loudness_lufs
        branding = branding_for(clip, edit, Look.now())
        now = fingerprint(clip, edit, get_style(edit.caption_style), loudness, branding)
        if now == fingerprint(order.clip, order.edit, order.style, loudness, order.branding):
            store.update_clip(clip.id, status="exported")


def _name(order: Order) -> str:
    return filenames.fill_pattern(
        order.settings.filename_pattern,
        {
            "title": order.clip.title or f"Clip {order.clip.rank}",
            "rank": str(order.clip.rank),
            "ratio": order.edit.ratio.replace(":", "x"),
            "date": date.today().isoformat(),
            "project": order.source.title,
        },
    )


def fingerprint(
    clip: Clip,
    edit: ClipEdit,
    style: CaptionStyle,
    loudness_lufs: float,
    branding: Branding = Branding(),
) -> str:
    """Identifies everything that is visible or audible in an export.

    Includes the fields of the style, because the user can change their own styles.
    Corrections outside the range of the clip make no difference.
    """
    look: dict[str, Any] = {
        "range": [clip.start_s, clip.end_s, clip.start_word, clip.end_word],
        "words": sorted(
            item for item in edit.word_edits.items() if clip.start_word <= item[0] <= clip.end_word
        ),
        "style": style.model_dump(exclude={"id", "name"}),
        "position": edit.caption_position,
        "ratio": edit.ratio,
        "loudness": float(loudness_lufs),
        "framing": asdict(edit.framing) if edit.framing.mode == "manual" else edit.framing.mode,
    }
    # Exports from before captions kept out of the way stay current.
    if clip.clear_captions and safe_area.keeps_clear(style, RATIOS[edit.ratio]):
        look["clear_captions"] = True
    # The cuts and not the choice: a choice that cuts nothing changes nothing. Left out
    # when there are none, so exports from before there were pauses stay current.
    if removed := pauses.removed_from(clip, edit):
        look["pauses"] = [[cut.start_s, cut.end_s] for cut in removed]
    # Only when there is one, so that exports from before there were logos stay current.
    if branding.logo:
        picture = branding.logo
        look["logo"] = {"id": picture.id, "opacity": picture.opacity, **asdict(picture.look)}
    if branding.title:
        look["title"] = [branding.title, branding.title_s]
    if edit.voice.parts and (
        placed := voice.place(pauses.timeline_of(clip, edit), edit.voice.parts)
    ):
        look["voice"] = [
            [
                item.part.recording,
                item.part.place,
                round(item.start_s, 3),
                sorted(item.part.word_edits.items()),
            ]
            for item in placed
        ]
    return hashlib.sha256(json.dumps(look, sort_keys=True).encode()).hexdigest()


def is_current(exported: Export, clip: Clip, edit: ClipEdit, look: Look | None = None) -> bool:
    """Whether the export still shows the clip as it is now. Says nothing about the file."""
    look = look or Look.now()
    return exported.fingerprint == fingerprint(
        clip,
        edit,
        get_style(edit.caption_style),
        look.settings.export.loudness_lufs,
        branding_for(clip, edit, look),
    )


#: Process-wide queue.
exports = ExportQueue()


def render_clip(clip_id: str) -> Export:
    """Export a clip and wait for it, in the same lane as the exports of the user.

    For worker threads only. Raises :class:`MediaMissing`, :class:`export.ExportError`, or
    :class:`ffmpeg.Cancelled` when the user or closing the app stops it.
    """
    clip = store.get_clip(clip_id)
    if clip is None:
        raise MediaMissing("The clip is gone.")
    task = exports.submit(clip, for_post=True)
    task.ended.wait()
    if task.export is not None:
        return task.export
    if task.status == "cancelled":
        raise ffmpeg.Cancelled("Cancelled.")
    raise export.ExportError(task.error_code or "internal", "The export failed.", task.space)
