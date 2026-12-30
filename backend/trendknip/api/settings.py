"""Settings, secrets, provider health, and system status."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from .. import config, models, system
from ..discover import planning
from ..providers import PROVIDERS, build_provider
from ..providers.base import ProviderStatus
from .errors import api_error, too_many_topics
from .schemas import ProviderStatusOut, SecretIn, SystemOut

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["settings"])


def _settings_out(settings: config.Settings) -> dict[str, Any]:
    return settings.model_dump(mode="json") | {
        "keys_present": {name: config.get_secret(name) is not None for name in config.SECRET_NAMES}
    }


def _merge(current: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    """Merge nested objects; anything else replaces the old value."""
    merged = dict(current)
    for key, value in update.items():
        old = merged.get(key)
        merged[key] = (
            _merge(old, value) if isinstance(old, dict) and isinstance(value, dict) else value
        )
    return merged


@router.get("/settings")
async def get_settings() -> dict[str, Any]:
    return await asyncio.to_thread(lambda: _settings_out(config.load()))


@router.put("/settings")
async def put_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """Merge a partial settings update and persist it."""
    payload.pop("keys_present", None)
    unknown = sorted(set(payload) - set(config.Settings.model_fields))
    if unknown:
        raise api_error(422, "invalid_settings", f"Unknown sections: {', '.join(unknown)}")

    current = await asyncio.to_thread(config.load)
    try:
        settings = config.Settings.model_validate(_merge(current.model_dump(mode="json"), payload))
    except ValidationError as exc:
        fields = [".".join(str(part) for part in error["loc"]) for error in exc.errors()]
        raise api_error(422, "invalid_settings", "Invalid settings.", fields=fields) from exc
    if settings.clips.min_duration_s >= settings.clips.max_duration_s:
        raise api_error(
            422,
            "invalid_settings",
            "The minimum must be below the maximum.",
            fields=["clips.min_duration_s"],
        )
    if settings.discover.interval_hours != current.discover.interval_hours:
        try:
            await asyncio.to_thread(planning.validate_interval, settings.discover.interval_hours)
        except planning.TooManyTopicsError as exc:
            raise too_many_topics(exc) from exc

    await asyncio.to_thread(config.save, settings)
    return await asyncio.to_thread(_settings_out, settings)


@router.put("/settings/secrets/{name}", status_code=204)
async def put_secret(name: str, payload: SecretIn) -> None:
    """Store an API key. Values are write-only and never read back."""
    if name not in config.SECRET_NAMES:
        raise HTTPException(status_code=404, detail="Unknown secret.")
    if not payload.value.strip():
        raise HTTPException(status_code=400, detail="The value cannot be empty.")
    try:
        await asyncio.to_thread(config.set_secret, name, payload.value.strip())
    except config.SecretStorageError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "keyring_unavailable", "message": str(exc)}
        ) from exc


@router.delete("/settings/secrets/{name}", status_code=204)
async def delete_secret(name: str) -> None:
    if name not in config.SECRET_NAMES:
        raise HTTPException(status_code=404, detail="Unknown secret.")
    await asyncio.to_thread(config.delete_secret, name)


@router.get("/providers/status", response_model=list[ProviderStatusOut])
async def providers_status() -> list[ProviderStatusOut]:
    """Live health for every provider, checked concurrently."""
    settings = config.load()

    async def check(name: str) -> ProviderStatusOut:
        provider_cls = PROVIDERS[name]
        has_key = config.get_secret(name) is not None if provider_cls.requires_key else True
        try:
            provider = build_provider(name, settings)
            status: ProviderStatus = await provider.health_check()
        except Exception as exc:
            status = ProviderStatus(name=name, available=False, detail=str(exc)[:200])

        return ProviderStatusOut(
            name=name,
            available=status.available,
            detail=status.detail,
            models=status.models,
            requires_key=provider_cls.requires_key,
            has_key=has_key,
        )

    return list(await asyncio.gather(*(check(name) for name in PROVIDERS)))


@router.get("/system", response_model=SystemOut)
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


@router.post("/system/models", status_code=204)
async def fetch_models() -> None:
    """Download any missing ML model bundles."""
    for key in models.MODELS:
        if not models.is_available(key):
            try:
                await asyncio.to_thread(models.ensure, key)
            except models.ModelDownloadError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
