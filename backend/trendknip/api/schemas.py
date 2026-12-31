"""Pydantic request and response models for the REST API.

The wire contract of docs/API.md, separate from the dataclasses in ``db.models`` that
mirror SQLite rows. A field is only public when it is listed here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..db import models, rights_store, store
from ..jobs.exports import ExportTask, is_current
from ..pipeline import editing, openings
from ..pipeline.pauses import timeline_of


class PathIn(BaseModel):
    """A file or folder the user chose in a dialog of the system."""

    path: str = Field(min_length=1)


class SourceOut(BaseModel):
    """Without the path: where the app keeps its copy is nobody's business."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    title: str
    url: str | None
    video_id: str | None
    filename: str | None
    channel: str | None
    duration_s: float
    width: int | None
    height: int | None
    fps: float | None
    has_audio: bool
    has_video: bool
    file_state: str
    size_bytes: int
    created_at: str
    rights: rights_store.Rights | None

    @classmethod
    def of(cls, source: models.Source) -> SourceOut:
        return cls.with_rights(source, rights_store.get(source.id))

    @classmethod
    def with_rights(cls, source: models.Source, rights: rights_store.Rights | None) -> SourceOut:
        # See rights.source_for_link: the database does not tell other websites apart.
        kind: str = "link" if source.type == "youtube" and not source.video_id else source.type
        if rights and rights.basis == "made":
            kind = "made"
        return cls.model_validate({**vars(source), "type": kind, "rights": rights})


class TranscriptWordOut(BaseModel):
    index: int
    text: str
    original: str
    start: float
    end: float


class ExportOut(BaseModel):
    id: str
    clip_id: str
    path: str
    filename: str
    exists: bool
    is_current: bool
    ratio: str
    style: str
    size_bytes: int
    created_at: str

    @classmethod
    def of(cls, export: models.Export, *, is_current: bool) -> ExportOut:
        path = Path(export.path)
        own = {"filename": path.name, "exists": path.is_file(), "is_current": is_current}
        return cls.model_validate({**vars(export), **own})


def _shows_clip(task: ExportTask) -> bool:
    clip = store.get_clip(task.order.clip.id)
    if clip is None or task.export is None:
        return False
    return is_current(task.export, clip, editing.edit_for(clip, store.get_job(clip.job_id)))


class ExportTaskOut(BaseModel):
    id: str
    clip_id: str
    clip_title: str
    job_id: str
    for_post: bool
    batch: str | None
    status: str
    progress: float
    error_code: str | None
    #: With ``disk_full``.
    needed_bytes: int | None
    free_bytes: int | None
    export: ExportOut | None

    @classmethod
    def of(cls, task: ExportTask) -> ExportTaskOut:
        return cls(
            id=task.id,
            clip_id=task.order.clip.id,
            clip_title=task.order.clip.title,
            job_id=task.order.clip.job_id,
            for_post=task.for_post,
            batch=task.batch,
            status=task.status,
            progress=round(task.progress, 3),
            error_code=task.error_code,
            needed_bytes=task.space.needed_bytes if task.space else None,
            free_bytes=task.space.free_bytes if task.space else None,
            export=ExportOut.of(task.export, is_current=_shows_clip(task)) if task.export else None,
        )


class BatchOut(BaseModel):
    tasks: list[ExportTaskOut]
    #: Approved clips that already have a file that matches.
    skipped: int


Ratio = Literal["9:16", "1:1", "16:9"]


class PauseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    word: int
    start_s: float
    end_s: float
    long: bool


class FillerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    word: int
    last_word: int
    text: str
    start_s: float
    end_s: float


class FramingModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mode: models.FramingMode
    x: float = Field(default=0.5, ge=0, le=1)
    y: float = Field(default=0.5, ge=0, le=1)


class TitleCardModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    show: models.TitleShow
    text: str | None = Field(default=None, max_length=300)


class OpeningOut(BaseModel):
    """How the clip opens where it starts now, see ``pipeline/openings.py``."""

    model_config = ConfigDict(from_attributes=True)

    text: str
    warnings: list[openings.Warning]
    better_start_word: int | None


class VoicePartModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recording: str = Field(max_length=32)
    place: models.VoicePlace
    #: Always that of the recording, whatever a client sends.
    duration_s: float = 0
    at_s: float = Field(default=0, ge=0)
    word_edits: dict[int, Annotated[str, Field(max_length=200)]] = {}


class VoiceModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    parts: list[VoicePartModel] = Field(max_length=20)
    script: str | None = Field(default=None, max_length=2000)


class ClipOut(BaseModel):
    id: str
    job_id: str
    rank: int
    start_s: float
    end_s: float
    duration_s: float
    start_word: int
    end_word: int
    title: str
    hook: str
    score: int
    reason: str
    status: str
    provider: str
    caption_style: str
    caption_position: float | None
    ratio: str
    framing: FramingModel
    logo: bool | None
    title_card: TitleCardModel
    voice: VoiceModel
    word_edits: dict[int, str]
    pauses: models.PauseMode
    kept_pauses: list[int]
    titles: list[str]
    opening_text: str
    description: str
    hashtags: list[str]
    opening: OpeningOut
    payoff_word: int | None
    cut_fillers: bool
    kept_fillers: list[int]
    clear_captions: bool
    exports: list[ExportOut]

    @classmethod
    def of(
        cls, clip: models.Clip, *, edit: models.ClipEdit, exports: list[models.Export]
    ) -> ClipOut:
        return cls(
            id=clip.id,
            job_id=clip.job_id,
            rank=clip.rank,
            start_s=clip.start_s,
            end_s=clip.end_s,
            duration_s=timeline_of(clip, edit).duration_s,
            start_word=clip.start_word,
            end_word=clip.end_word,
            title=clip.title,
            hook=clip.hook,
            score=clip.score,
            reason=clip.reason,
            status=clip.status,
            provider=clip.provider,
            caption_style=edit.caption_style,
            caption_position=edit.caption_position,
            ratio=edit.ratio,
            framing=FramingModel.model_validate(edit.framing),
            logo=edit.logo,
            title_card=TitleCardModel.model_validate(edit.title_card),
            voice=VoiceModel.model_validate(edit.voice),
            word_edits=edit.word_edits,
            pauses=edit.pauses,
            kept_pauses=edit.kept_pauses,
            titles=clip.titles,
            opening_text=clip.opening_text,
            description=clip.description,
            hashtags=clip.hashtags,
            opening=OpeningOut.model_validate(openings.of_clip(clip)),
            payoff_word=clip.payoff_word,
            cut_fillers=edit.cut_fillers,
            kept_fillers=edit.kept_fillers,
            clear_captions=clip.clear_captions,
            exports=[
                ExportOut.of(export, is_current=is_current(export, clip, edit))
                for export in exports
            ],
        )


class WordRangeIn(BaseModel):
    """The first and the last word, both included."""

    model_config = ConfigDict(extra="forbid")

    start_word: int = Field(ge=0)
    end_word: int = Field(ge=0)


class ClipPatchIn(BaseModel):
    """Fields left out stay the same. Only ``caption_position`` and ``logo`` can be
    set to null."""

    model_config = ConfigDict(extra="forbid")

    start_word: int | None = Field(default=None, ge=0)
    end_word: int | None = Field(default=None, ge=0)
    start_s: float | None = Field(default=None, ge=0)
    end_s: float | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, max_length=300)
    #: "exported" is for the app itself to say.
    status: Literal["candidate", "kept", "discarded"] | None = None
    caption_style: str | None = None
    caption_position: float | None = Field(default=None, ge=0, le=1)
    ratio: Ratio | None = None
    framing: FramingModel | None = None
    logo: bool | None = None
    title_card: TitleCardModel | None = None
    voice: VoiceModel | None = None
    word_edits: dict[int, Annotated[str, Field(max_length=200)]] | None = None
    pauses: models.PauseMode | None = None
    kept_pauses: list[int] | None = None
    cut_fillers: bool | None = None
    kept_fillers: list[int] | None = None
    clear_captions: bool | None = None


class StorageOut(BaseModel):
    root: str
    free_bytes: int
    media_bytes: int
    work_bytes: int
    exports_bytes: int
    models_bytes: int


class SecretIn(BaseModel):
    value: str
    #: The server the interface named next to the field (``key_servers.current``).
    server: str | None = None
