"""Pydantic request and response models for the REST API.

The wire contract of docs/API.md, separate from the dataclasses in ``db.models`` that
mirror SQLite rows. A field is only public when it is listed here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..db import models
from ..jobs.exports import ExportTask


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
    rights: None = None  # phase 4

    @classmethod
    def of(cls, source: models.Source) -> SourceOut:
        return cls.model_validate(source)


class JobSettingsIn(BaseModel):
    """Per-job overrides. Anything omitted falls back to saved settings."""

    provider: str | None = None
    whisper_model: str | None = None
    language: str | None = None
    min_duration_s: float | None = Field(default=None, gt=0)
    max_duration_s: float | None = Field(default=None, gt=0)
    max_clips: int | None = Field(default=None, ge=1, le=50)
    caption_style: str | None = None
    ratio: Literal["9:16", "1:1", "16:9"] | None = None


class JobCreateIn(BaseModel):
    source_id: str
    settings: JobSettingsIn = Field(default_factory=JobSettingsIn)


class JobOut(BaseModel):
    id: str
    source_id: str
    status: str
    current_stage: str
    progress: float
    error: str | None = None
    provider: str
    created_at: str
    updated_at: str
    started_at: str | None = None
    finished_at: str | None = None
    source: SourceOut | None = None

    @classmethod
    def of(cls, job: models.Job, source: models.Source | None = None) -> JobOut:
        return cls(
            id=job.id,
            source_id=job.source_id,
            status=job.status,
            current_stage=job.current_stage,
            progress=job.progress,
            error=job.error,
            provider=job.provider,
            created_at=job.created_at,
            updated_at=job.updated_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            source=SourceOut.of(source) if source else None,
        )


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
    ratio: str
    style: str
    size_bytes: int
    created_at: str

    @classmethod
    def of(cls, export: models.Export) -> ExportOut:
        path = Path(export.path)
        return cls.model_validate({**vars(export), "filename": path.name, "exists": path.is_file()})


class ExportTaskOut(BaseModel):
    id: str
    clip_id: str
    status: str
    progress: float
    error_code: str | None
    export: ExportOut | None

    @classmethod
    def of(cls, task: ExportTask) -> ExportTaskOut:
        return cls(
            id=task.id,
            clip_id=task.order.clip.id,
            status=task.status,
            progress=round(task.progress, 3),
            error_code=task.error_code,
            export=ExportOut.of(task.export) if task.export else None,
        )


Ratio = Literal["9:16", "1:1", "16:9"]


class FramingModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mode: models.FramingMode
    x: float = Field(default=0.5, ge=0, le=1)
    y: float = Field(default=0.5, ge=0, le=1)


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
    word_edits: dict[int, str]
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
            duration_s=clip.duration_s,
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
            word_edits=edit.word_edits,
            exports=[ExportOut.of(export) for export in exports],
        )


class ClipPatchIn(BaseModel):
    """Fields left out stay the same. Only ``caption_position`` can be set to null."""

    model_config = ConfigDict(extra="forbid")

    start_word: int | None = Field(default=None, ge=0)
    end_word: int | None = Field(default=None, ge=0)
    start_s: float | None = Field(default=None, ge=0)
    end_s: float | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, max_length=300)
    status: models.ClipStatus | None = None
    caption_style: str | None = None
    caption_position: float | None = Field(default=None, ge=0, le=1)
    ratio: Ratio | None = None
    framing: FramingModel | None = None
    word_edits: dict[int, Annotated[str, Field(max_length=200)]] | None = None


class StorageOut(BaseModel):
    root: str
    free_bytes: int
    media_bytes: int
    work_bytes: int
    exports_bytes: int
    models_bytes: int


class ProviderStatusOut(BaseModel):
    name: str
    available: bool
    detail: str = ""
    models: list[str] = Field(default_factory=list)
    requires_key: bool = True
    has_key: bool = False


class SecretIn(BaseModel):
    value: str


class SystemOut(BaseModel):
    ready: bool
    python_version: str
    platform: str
    ffmpeg_version: str | None
    has_libass: bool
    nvenc_works: bool
    accel: str
    gpu_name: str | None
    compute_type: str
