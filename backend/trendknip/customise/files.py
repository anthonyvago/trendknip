"""A folder with one JSON file per item."""

from __future__ import annotations

import contextlib
import json
import logging
import os
import re
import secrets
import tempfile
from pathlib import Path
from typing import Any

from .. import paths
from .validation import MAX_BYTES, MAX_NAME, Check, InvalidFile, parse, validate

log = logging.getLogger(__name__)

#: The prefix keeps an ID away from built-in ones, also those of a later version,
#: and makes it safe as a file name: Windows does not accept names such as "con".
_USER_ID = re.compile(r"user-[a-z0-9]{8,32}")


def is_user_id(item_id: str) -> bool:
    return _USER_ID.fullmatch(item_id) is not None


def new_user_id() -> str:
    return f"user-{secrets.token_hex(6)}"


def write_atomic(path: Path, text: str) -> None:
    """Write a whole file or nothing, also when the disk fills up halfway."""
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".trendknip-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
        os.replace(temporary, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


class JsonFolder:
    """The user's own items of one kind. Only valid items get in or out."""

    def __init__(self, folder: str, check: Check, suffix: str) -> None:
        self._folder = folder
        self._check = check
        self.suffix = suffix

    def _path(self, item_id: str) -> Path:
        return paths.root() / self._folder / f"{item_id}.json"

    def all(self) -> list[dict[str, Any]]:
        files = sorted((paths.root() / self._folder).glob("user-*.json"))
        items = [item for file in files if (item := self.get(file.stem))]
        return sorted(items, key=lambda item: item["name"].casefold())

    def get(self, item_id: str) -> dict[str, Any] | None:
        """One item, or None when it does not exist or its file is damaged."""
        if not is_user_id(item_id):
            return None
        try:
            item = self._read(self._path(item_id))
        except FileNotFoundError:
            return None
        except (OSError, InvalidFile) as exc:
            log.warning("Skipped %s/%s.json: %s", self._folder, item_id, type(exc).__name__)
            return None
        return item | {"id": item_id}

    def save(self, item_id: str, content: Any) -> dict[str, Any]:
        """Create or replace an item. Raises :class:`InvalidFile`."""
        item = validate(content, self._check)
        if not is_user_id(item_id) or item["id"] != item_id:
            raise InvalidFile([{"field": "id", "code": "bad_id"}])
        path = self._path(item_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, _to_json(item))
        return item

    def delete(self, item_id: str) -> bool:
        if not is_user_id(item_id):
            return False
        try:
            self._path(item_id).unlink()
        except FileNotFoundError:
            return False
        return True

    def import_file(self, path: Path) -> dict[str, Any]:
        """Add an item from a shared file. It never replaces an existing one."""
        item = self._read(path)
        existing = self.all()
        if not is_user_id(item["id"]) or self._path(item["id"]).exists():
            item["id"] = new_user_id()
        item["name"] = _free_name(item["name"], {other["name"] for other in existing})
        return self.save(item["id"], item)

    def export_file(self, item: dict[str, Any], path: Path) -> None:
        write_atomic(path, _to_json(item))

    def _read(self, path: Path) -> dict[str, Any]:
        with path.open("rb") as file:
            # One byte more than allowed is enough to know that a file is too large.
            return validate(parse(file.read(MAX_BYTES + 1)), self._check)


def _to_json(item: dict[str, Any]) -> str:
    return json.dumps(item, indent=2, ensure_ascii=False) + "\n"


def _free_name(name: str, taken: set[str]) -> str:
    candidate, number = name, 2
    while candidate in taken:
        ending = f" {number}"
        candidate, number = name[: MAX_NAME - len(ending)] + ending, number + 1
    return candidate
