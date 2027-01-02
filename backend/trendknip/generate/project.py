"""Turn a finished video into a project with one clip."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .. import config, files, paths
from ..db import rights_store, store
from ..db.generate_store import Generation
from ..db.models import Clip, ClipEdit, Framing, Job, Source, new_id, utcnow
from ..db.models import Transcript as TranscriptRow
from ..db.rights_store import Rights
from ..importers.files import ACCEPTED_FORMATS, store_media
from ..jobs.previews import make_thumbnail, previews
from ..pipeline import captions, editing, ffmpeg
from ..pipeline.captions import clean_text
from ..pipeline.transcript import Transcript
from . import PROVIDER
from .comfyui import ComfyError

MAX_TITLE = 60


def make(generation: Generation, video: Path, *, cancelled: Callable[[], bool]) -> Source:
    """``video`` is a temporary file, in a folder of our own.

    The source gets the id of the generation. An attempt that broke off halfway is therefore
    found again, and replaced.
    """
    discard(generation)
    ready = _with_sound(video, cancelled)
    title = title_for(generation.prompt)
    info = store_media(ready, generation.id, owned=True, progress=lambda _: None)
    source = store.create_source(
        Source(
            id=generation.id,
            type="upload",
            path=str(info.path),
            title=title,
            duration_s=info.duration_s,
            width=info.width,
            height=info.height,
            fps=info.fps,
            has_audio=info.has_audio,
            has_video=info.has_video,
            size_bytes=info.path.stat().st_size,
        )
    )
    rights_store.save(source.id, Rights("made"))
    make_thumbnail(source)
    previews.get(source)
    _add_clip(generation, source, title)
    return source


def discard(generation: Generation) -> None:
    """Remove what an earlier attempt left behind."""
    if store.get_source(generation.id) is not None:
        jobs = store.list_jobs_for_source(generation.id)
        store.delete_source(generation.id)
        for job in jobs:
            files.remove_folder(paths.job_work_dir(job.id))
    files.remove_folder(paths.source_media_dir(generation.id))


def title_for(prompt: str) -> str:
    """The start of the description, in whole words."""
    text = clean_text(prompt)
    if len(text) <= MAX_TITLE:
        return text or "Video"
    words = text[: MAX_TITLE + 1].rsplit(" ", 1)
    return words[0].rstrip(" .,;:") if len(words) > 1 else text[:MAX_TITLE]


def _with_sound(video: Path, cancelled: Callable[[], bool]) -> Path:
    """Add silence, which the rest of the app needs, and drop what ComfyUI wrote in the file.

    That is the whole description of the video. Left in place, everybody who gets an
    exported clip could read it.
    """
    info = ffmpeg.probe(video, formats=ACCEPTED_FORMATS)
    if not info.has_video:
        raise ComfyError("comfyui_no_video", "The file has no picture.")
    ready = video.with_name("ready.mp4")
    sound = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    track = "1:a"
    if info.has_audio:
        sound, track = [], f"0:{info.audio_index}"
    ffmpeg.run(
        [
            *("-i", str(video), *sound),
            *("-map", ffmpeg.MAIN_PICTURE, "-map", track, "-map_metadata", "-1", "-shortest"),
            *("-c:v", "copy", "-c:a", "aac", str(ready)),
        ],
        cancelled=cancelled,
    )
    return ready


def _add_clip(generation: Generation, source: Source, title: str) -> None:
    settings = config.load()
    now = utcnow()
    job = store.create_job(
        Job(
            id=new_id(),
            source_id=source.id,
            status="done",
            progress=1.0,
            provider=PROVIDER,
            settings=settings.model_dump(mode="json"),
            started_at=generation.started_at or now,
            finished_at=now,
        )
    )
    # Nothing is said, but everything that works with clips looks for the words.
    words = editing.transcript_file(job.id)
    Transcript(source=PROVIDER).save(words)
    store.upsert_transcript(TranscriptRow(job.id, str(words), source=PROVIDER))
    clip = store.add_clip(
        Clip(
            id=new_id(),
            job_id=job.id,
            start_s=0.0,
            end_s=source.duration_s,
            start_word=0,
            end_word=-1,
            title=title,
            provider=PROVIDER,
        )
    )
    store.upsert_clip_edit(
        ClipEdit(
            clip_id=clip.id,
            caption_style=_style(settings.export.caption_style),
            ratio=generation.ratio,
            # It was made in this shape. Looking for faces would only take time.
            framing=Framing("center"),
        )
    )


def _style(chosen: str) -> str:
    """Users can delete their own styles."""
    try:
        return captions.get_style(chosen).id
    except ValueError:
        return config.ExportSettings().caption_style
