"""Settings and secrets."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from .. import config
from ..discover import planning
from ..discover.service import feed_service
from ..providers.base import is_possible_key
from .errors import api_error, too_many_topics
from .schemas import SecretIn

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

    regions: list[str] = []

    def change(current: config.Settings) -> config.Settings:
        settings = _changed(current, payload)
        regions.extend((current.discover.region, settings.discover.region))
        return settings

    settings = await asyncio.to_thread(config.update, change)
    if regions[0] != regions[1]:
        await feed_service.region_changed()
    return await asyncio.to_thread(_settings_out, settings)


def _changed(current: config.Settings, payload: dict[str, Any]) -> config.Settings:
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
            planning.validate_interval(settings.discover.interval_hours)
        except planning.TooManyTopicsError as exc:
            raise too_many_topics(exc) from exc
    return settings


@router.put("/settings/secrets/{name}", status_code=204)
async def put_secret(name: str, payload: SecretIn) -> None:
    """Store an API key. Values are write-only and never read back."""
    if name not in config.SECRET_NAMES:
        raise HTTPException(status_code=404, detail="Unknown secret.")
    if not payload.value.strip():
        raise HTTPException(status_code=400, detail="The value cannot be empty.")
    if not is_possible_key(payload.value.strip()):
        raise api_error(422, "invalid_key", "The key has characters that no key has.")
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
