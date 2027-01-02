"""Settings and secrets."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from .. import config
from ..addresses import AddressError, check, origin, with_scheme
from ..discover import planning
from ..discover.service import feed_service
from ..generate import address as comfyui_address
from ..providers import needs_notice
from ..providers.base import is_possible_key
from .errors import api_error, too_many_topics
from .schemas import SecretIn

router = APIRouter(prefix="/api", tags=["settings"])


#: Parts of the answer that are not settings, so they are ignored when they come back.
_READ_ONLY = ("version", "export_folder", "keys_present", "key_servers", "ai_receivers", "old_keys")


def _settings_out(settings: config.Settings) -> dict[str, Any]:
    servers = {
        name: {"current": _server(settings, name), "stored": config.secret_origin(name)}
        for name in config.SECRET_NAMES
    }
    suggested = config.suggested_export_folder(settings.export)
    return settings.model_dump(mode="json") | {
        "export_folder": {
            "path": str(config.export_folder(settings.export)),
            "suggested": str(suggested) if suggested else None,
        },
        "keys_present": {
            name: server["stored"] is not None and server["stored"] == server["current"]
            for name, server in servers.items()
        },
        "key_servers": servers,
        #: Of services that the app no longer uses.
        "old_keys": config.old_secrets(),
        "ai_receivers": {
            name: {
                "server": settings.receiver(name),
                "needs_notice": needs_notice(settings, name),
            }
            for name in config.AI_PROVIDERS
        },
    }


def _server(settings: config.Settings, name: str) -> str | None:
    """The server a key would go to now, or None when the address is not usable."""
    address = settings.address_for(name)
    try:
        return origin(address) if address else None
    except AddressError:
        return None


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
    for name in _READ_ONLY:
        payload.pop(name, None)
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
    # Only a new file changes the logo, see trendknip/logo.py.
    settings.branding.logo = current.branding.logo
    _check_addresses(current, settings)
    try:
        settings.generate.comfyui_url = comfyui_address.normalise(settings.generate.comfyui_url)
    except AddressError as exc:
        raise api_error(422, exc.code, str(exc), fields=["generate.comfyui_url"]) from exc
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


def _check_addresses(current: config.Settings, settings: config.Settings) -> None:
    """Refuse unsafe new addresses, and keep stored keys at the server they are for."""
    fields = [
        (f"providers.{name}.base_url", current.provider(name).base_url, chosen.base_url)
        for name, chosen in settings.providers.items()
    ]
    before, after = current.publish.postiz_url, settings.publish.postiz_url
    fields.append(("publish.postiz_url", before, with_scheme(after) if after.strip() else ""))
    for field, old, new in fields:
        if new and new != old:
            try:
                check(new)
            except AddressError as exc:
                raise api_error(422, exc.code, str(exc), fields=[field]) from exc

    for name in config.SECRET_NAMES:
        if current.address_for(name) != settings.address_for(name):
            try:
                config.bind_secret(name)
            except config.SecretStorageError as exc:
                raise api_error(503, "keyring_unavailable", str(exc)) from exc


@router.put("/settings/secrets/{name}", status_code=204)
async def put_secret(name: str, payload: SecretIn) -> None:
    """Store an API key. Values are write-only and never read back."""
    if name not in config.SECRET_NAMES:
        raise HTTPException(status_code=404, detail="Unknown secret.")
    if not payload.value.strip():
        raise HTTPException(status_code=400, detail="The value cannot be empty.")
    if not is_possible_key(payload.value.strip()):
        raise api_error(422, "invalid_key", "The key has characters that no key has.")

    def store() -> None:
        address = config.load().address_for(name)
        if address is None:
            raise api_error(422, "address_missing", "First fill in the address of the server.")
        try:
            check(address)
        except AddressError as exc:
            raise api_error(422, exc.code, str(exc)) from exc
        # The user saw which server the key is for. If that changed, ask again.
        if payload.server is not None and payload.server != origin(address):
            raise api_error(409, "address_changed", "The key was entered for another server.")
        config.set_secret(name, payload.value.strip(), address)

    await _keep(store)


@router.delete("/settings/secrets/{name}", status_code=204)
async def delete_secret(name: str) -> None:
    if name not in (*config.SECRET_NAMES, *config.OLD_SECRET_NAMES):
        raise HTTPException(status_code=404, detail="Unknown secret.")
    await _keep(lambda: config.delete_secret(name))


async def _keep(change: Callable[[], None]) -> None:
    """Run a change to the keyring, and tell when it did not work."""
    try:
        await asyncio.to_thread(change)
    except config.SecretStorageError as exc:
        raise api_error(503, "keyring_unavailable", str(exc)) from exc
