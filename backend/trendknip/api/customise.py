"""Themes and caption styles made by the user (docs/API.md, "Customise")."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import config
from ..customise.files import JsonFolder
from ..customise.styles import READ_ONLY, styles
from ..customise.themes import BUILTIN_IDS, themes
from ..customise.validation import InvalidFile, parse
from ..pipeline.captions import DEFAULT_STYLE, PRESETS
from .errors import api_error

router = APIRouter(prefix="/api", tags=["customise"])


class PathIn(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


def _invalid(code: str, exc: InvalidFile) -> HTTPException:
    return api_error(422, code, str(exc), problems=exc.problems)


def _import(folder: JsonFolder, path: Path, code: str) -> dict[str, Any]:
    if path.suffix.lower() != folder.suffix:
        raise api_error(
            422, "wrong_file_type", f"Expected {folder.suffix}.", expected=folder.suffix
        )
    if not path.is_absolute() or not path.is_file():
        raise api_error(404, "file_missing", "The file does not exist.")
    try:
        return folder.import_file(path)
    except InvalidFile as exc:
        raise _invalid(code, exc) from exc
    except OSError as exc:
        raise api_error(422, "cannot_read", type(exc).__name__) from exc


def _export(folder: JsonFolder, item_id: str, path: Path) -> None:
    item = folder.get(item_id)
    if item is None:
        raise api_error(404, "not_found", "There is no such item.")
    check_destination(path, folder.suffix)
    try:
        folder.export_file(item, path)
    except OSError as exc:
        raise api_error(422, "cannot_write", type(exc).__name__) from exc


def check_destination(path: Path, suffix: str) -> None:
    """The fixed suffix keeps an export from replacing some other file of the user."""
    if path.suffix.lower() != suffix:
        raise api_error(422, "wrong_file_type", f"Expected {suffix}.", expected=suffix)
    if not path.is_absolute() or not path.parent.is_dir():
        raise api_error(422, "cannot_write", "The folder does not exist.")


# -- Themes ------------------------------------------------------------------


@router.get("/themes")
async def list_themes() -> list[dict[str, Any]]:
    return await asyncio.to_thread(themes.all)


@router.post("/themes/import", status_code=201)
async def import_theme(payload: PathIn) -> dict[str, Any]:
    return await asyncio.to_thread(_import, themes, Path(payload.path), "bad_theme")


@router.put("/themes/{theme_id}")
async def put_theme(theme_id: str, request: Request) -> dict[str, Any]:
    if theme_id in BUILTIN_IDS:
        raise api_error(409, "builtin", "Built-in themes cannot be changed.")
    try:
        content = parse(await request.body())
        return await asyncio.to_thread(themes.save, theme_id, content)
    except InvalidFile as exc:
        raise _invalid("bad_theme", exc) from exc


@router.delete("/themes/{theme_id}", status_code=204)
async def delete_theme(theme_id: str) -> None:
    if theme_id in BUILTIN_IDS:
        raise api_error(409, "builtin", "Built-in themes cannot be removed.")

    def delete() -> None:
        if not themes.delete(theme_id):
            raise api_error(404, "not_found", "There is no such theme.")
        defaults = config.AppearanceSettings()

        def stop_using(settings: config.Settings) -> config.Settings:
            for slot in ("theme", "light_theme", "dark_theme"):
                if getattr(settings.appearance, slot) == theme_id:
                    setattr(settings.appearance, slot, getattr(defaults, slot))
            return settings

        config.update(stop_using)

    await asyncio.to_thread(delete)


@router.post("/themes/{theme_id}/export", status_code=204)
async def export_theme(theme_id: str, payload: PathIn) -> None:
    await asyncio.to_thread(_export, themes, theme_id, Path(payload.path))


# -- Caption styles ----------------------------------------------------------
# GET /caption-styles lists the built-in ones as well and lives in clips.py.


@router.post("/caption-styles/import", status_code=201)
async def import_style(payload: PathIn) -> dict[str, Any]:
    return await asyncio.to_thread(_import, styles, Path(payload.path), "bad_style")


@router.put("/caption-styles/{style_id}")
async def put_style(style_id: str, request: Request) -> dict[str, Any]:
    if style_id in PRESETS:
        raise api_error(409, "builtin", "Built-in styles cannot be changed.")
    try:
        content = parse(await request.body())
        if isinstance(content, dict):
            content = {key: value for key, value in content.items() if key not in READ_ONLY}
        return await asyncio.to_thread(styles.save, style_id, content)
    except InvalidFile as exc:
        raise _invalid("bad_style", exc) from exc


@router.delete("/caption-styles/{style_id}", status_code=204)
async def delete_style(style_id: str) -> None:
    if style_id in PRESETS:
        raise api_error(409, "builtin", "Built-in styles cannot be removed.")

    def delete() -> None:
        if not styles.delete(style_id):
            raise api_error(404, "not_found", "There is no such style.")

        def stop_using(settings: config.Settings) -> config.Settings:
            if settings.export.caption_style == style_id:
                settings.export.caption_style = DEFAULT_STYLE
            return settings

        config.update(stop_using)

    await asyncio.to_thread(delete)


@router.post("/caption-styles/{style_id}/export", status_code=204)
async def export_style(style_id: str, payload: PathIn) -> None:
    await asyncio.to_thread(_export, styles, style_id, Path(payload.path))
