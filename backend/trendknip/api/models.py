"""Speech and face models, and what this computer can run."""

from __future__ import annotations

import asyncio
import os
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from .. import config, models, system
from ..create.voices.local import SETS
from ..db import store
from ..jobs.framer import framer
from ..pipeline.engines import apple_gpu
from .errors import api_error

router = APIRouter(prefix="/api", tags=["models"])


class DownloadOut(BaseModel):
    progress: float
    error_code: str | None
    #: With ``disk_full``.
    needed_bytes: int | None
    free_bytes: int | None


class ModelOut(BaseModel):
    id: str
    kind: Literal["speech", "face", "voice"]
    size_bytes: int
    installed: bool
    recommended: bool
    download: DownloadOut | None
    #: How the trial of a Mac's graphics chip ended, see pipeline/engines/apple_gpu.py.
    chip: apple_gpu.Answer | None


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


def _recommended_model() -> str:
    gpu = system.gpu()
    usable = config.load().whisper.use_gpu and gpu.accel == "cuda"
    return models.recommend(
        memory_bytes=system.total_memory_bytes(),
        cores=os.cpu_count() or 1,
        vram_mb=gpu.vram_mb if usable else None,
    )


def _model_out(spec: models.ModelSpec, recommended: str) -> ModelOut:
    download = models.current_download(spec.id)
    space = download.error.space if download and download.error else None
    return ModelOut(
        id=spec.id,
        kind=spec.kind,
        size_bytes=spec.size_bytes,
        installed=models.is_installed(spec.id),
        # There is only one face model, and framing needs it.
        recommended=spec.kind == "face" or spec.id == recommended,
        download=DownloadOut(
            progress=round(download.progress, 4),
            error_code=download.error.code if download.error else None,
            needed_bytes=space.needed_bytes if space else None,
            free_bytes=space.free_bytes if space else None,
        )
        if download
        else None,
        chip=apple_gpu.answer(spec.id)
        if spec.kind == "speech" and system.gpu().accel == "mps"
        else None,
    )


def _spec(model_id: str) -> models.ModelSpec:
    spec = models.MODELS.get(model_id)
    if spec is None:
        raise api_error(404, "model_missing", "There is no such model.")
    return spec


@router.get("/models")
async def list_models() -> list[ModelOut]:
    def read() -> list[ModelOut]:
        recommended = _recommended_model()
        return [_model_out(spec, recommended) for spec in models.MODELS.values()]

    return await asyncio.to_thread(read)


@router.post("/models/{model_id}/download", status_code=202)
async def download_model(model_id: str) -> ModelOut:
    """Start a download, or continue one that stopped. ``GET /models`` shows progress."""
    spec = _spec(model_id)

    def start() -> ModelOut:
        if not models.is_installed(model_id):
            _check_agreed(spec)
            models.start_download(model_id)
        return _model_out(spec, _recommended_model())

    return await asyncio.to_thread(start)


@router.delete("/models/{model_id}", status_code=204)
async def delete_model(model_id: str) -> None:
    """Remove a model, or stop its download."""
    spec = _spec(model_id)

    def remove() -> None:
        if spec.kind == "face" and framer.is_working():
            raise api_error(409, "busy", "The app is looking for faces.")
        for job in store.list_jobs(status="running"):
            if spec.kind == "face" or job.settings["whisper"]["model"] == model_id:
                raise api_error(409, "busy", "A running job uses this model.")
        if spec.kind == "voice":
            _stop_voices(model_id)
        models.remove(model_id)

    await asyncio.to_thread(remove)


def _check_agreed(spec: models.ModelSpec) -> None:
    """A set of voices can have rules that the user has to see, see ``POST /create/voice-sets``."""
    one = next((one for one in SETS if one.model_id == spec.id), None)
    if one and one.id not in config.load().create.voice_sets:
        raise api_error(
            409, "voice_download_required", "The user has to say yes first.", sets=[one.id]
        )


def _stop_voices(model_id: str) -> None:
    """Its next download asks again, so it does not come back by itself."""
    one = next(one for one in SETS if one.model_id == model_id)

    def forget(settings: config.Settings) -> config.Settings:
        settings.create.voice_sets = [s for s in settings.create.voice_sets if s != one.id]
        return settings

    config.update(forget)
    one.stop()


@router.get("/system")
async def system_status() -> SystemOut:
    report = await asyncio.to_thread(system.refresh)
    return SystemOut(
        ready=report.ready,
        python_version=report.python_version,
        platform=report.platform,
        ffmpeg_version=report.ffmpeg.version,
        has_libass=report.ffmpeg.has_libass,
        nvenc_works=report.ffmpeg.nvenc_works,
        accel=report.gpu.accel,
        gpu_name=report.gpu.name,
        compute_type=report.gpu.compute_type,
    )
