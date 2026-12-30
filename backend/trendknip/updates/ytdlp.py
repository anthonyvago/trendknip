"""Newer versions of yt-dlp, without a new version of the app (SPECIFICATION.md, 11).

YouTube changes often, and yt-dlp follows within days. Every version gets a folder
of its own and is never changed after that. ``state.json`` names the one in use, so
switching is one atomic write. Anything wrong with a folder means the version that
comes with the app is used.

The pattern comes from ``ytdlp_runtime.py`` in zhouxiaoka/autoclip; no code was copied.
"""

from __future__ import annotations

import asyncio
import base64
import csv
import errno
import hashlib
import json
import logging
import os
import re
import shutil
import threading
import zipfile
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime, timedelta
from email.parser import Parser
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from .. import config, paths, rights
from ..db import store
from ..db.models import utcnow
from ..importers.ytdlp_engine import WorkerError, in_use, run_worker

log = logging.getLogger(__name__)

Action = Literal["check", "update", "rollback"]

INDEX = "https://pypi.org/pypi"
FILE_HOST = "files.pythonhosted.org"
MAX_WHEEL_BYTES = 30_000_000
MAX_UNPACKED_BYTES = 150_000_000
SELF_TEST_TIMEOUT_S = 60
AUTO_CHECK_INTERVAL = timedelta(days=1)

#: Only plain numbers, because the version becomes the name of a folder.
_VERSION = re.compile(r"\d+(\.\d+)+")


class UpdateFailed(RuntimeError):
    """``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class State:
    #: None is the version that comes with the app, here and in ``previous``.
    active: str | None = None
    previous: str | None = None
    #: The user went back from this one, so it is not installed again by itself.
    rejected: str | None = None
    latest: str | None = None
    checked_at: str | None = None
    error_code: str | None = None


_activity: Literal["idle", "checking", "installing", "testing"] = "idle"
#: Set when the outcome of an action could not be written to disk.
_unsaved_error: str | None = None
_starting = threading.Lock()


# --------------------------------------------------------------------------
# What is installed
# --------------------------------------------------------------------------


def _root() -> Path:
    return paths.root() / "updates" / "ytdlp"


def _state_path() -> Path:
    return _root() / "state.json"


def _read() -> State:
    try:
        raw = json.loads(_state_path().read_text(encoding="utf-8"))
        state = State(**{f.name: raw.get(f.name) for f in fields(State)})
        for value in asdict(state).values():
            if value is not None and not isinstance(value, str):
                raise ValueError("Unexpected type.")
        for version in (state.active, state.previous, state.latest):
            if version is not None:
                _key(version)
        return state
    except FileNotFoundError:
        return State()
    except (OSError, ValueError, AttributeError, UpdateFailed):
        log.warning("The yt-dlp state is damaged; using the version of the app.")
        return State()


def _write(state: State) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(asdict(state)), encoding="utf-8")
    os.replace(temporary, path)


def _key(version: str) -> tuple[int, ...]:
    if not _VERSION.fullmatch(version):
        raise UpdateFailed("update_failed", "Unexpected version number.")
    return tuple(int(part) for part in version.split("."))


def bundled_version() -> str:
    return installed_version("yt-dlp")


def _usable(version: str | None) -> Path | None:
    """The folder of a version, if it is undamaged and newer than the bundled one."""
    if version is None or _key(version) <= _key(bundled_version()):
        return None
    folder = _root() / version
    return folder if _is_intact(folder) else None


def library() -> Path | None:
    """Folder of the yt-dlp to use. None means the one that comes with the app."""
    return _usable(_read().active)


def _is_intact(folder: Path) -> bool:
    """Whether the folder holds exactly the files of the wheels, compared by hash."""
    records = [
        next(folder.glob(f"{name}-*.dist-info/RECORD"), None) for name in ("yt_dlp", "yt_dlp_ejs")
    ]
    listed = set()
    try:
        for record in records:
            if record is None:
                return False
            with record.open(encoding="utf-8", newline="") as rows:
                for name, expected, _size in csv.reader(rows):
                    # Only the list itself has no hash.
                    if expected and _record_hash(folder / name) != expected:
                        return False
                    listed.add(folder / name)
        return listed == {path for path in folder.rglob("*") if not path.is_dir()}
    except (OSError, ValueError):
        return False


def _record_hash(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def status() -> dict[str, Any]:
    activity = _activity  # First: once this is "idle", the file has the outcome.
    state = _read()
    bundled = bundled_version()
    active = state.active if _usable(state.active) else None
    previous = state.previous if _usable(state.previous) else None
    return {
        "active": active or bundled,
        "bundled": bundled,
        "latest": state.latest,
        "previous": (previous or bundled) if active else None,
        "state": activity,
        "error_code": _unsaved_error or state.error_code,
        "checked_at": state.checked_at,
    }


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------


def start(action: Action) -> None:
    """Begin an action. Checking and updating continue in the background.

    Raises :class:`UpdateFailed` with ``busy`` or ``no_previous_version``.
    """
    global _activity
    with _starting:
        if _activity != "idle":
            raise UpdateFailed("busy", "Another update action is running.")
        if action == "rollback" and status()["previous"] is None:
            raise UpdateFailed("no_previous_version", "There is no previous version.")
        if action != "check" and (
            store.list_jobs(limit=1, status="running") or not in_use.acquire(blocking=False)
        ):
            raise UpdateFailed("busy", "A video is being processed.")
        _activity = "checking" if action == "check" else "installing"

    if action == "rollback":
        _run(action)
    else:
        threading.Thread(target=_run, args=(action,), name="ytdlp-update", daemon=True).start()


def _run(action: Action) -> None:
    global _activity, _unsaved_error
    state = _read()
    try:
        {"check": _check, "update": _update, "rollback": _roll_back}[action](state)
        state.error_code = None
    except UpdateFailed as exc:
        log.warning("yt-dlp %s failed with %s: %s", action, exc.code, exc)
        state.error_code = exc.code
    except httpx.TransportError as exc:
        log.warning("yt-dlp %s failed: %s", action, type(exc).__name__)
        state.error_code = "offline"
    except Exception as exc:
        log.exception("yt-dlp %s failed.", action)
        state.error_code = _code_for(exc)
    try:
        _write(state)
        _unsaved_error = None
        if action != "check":
            _prune(state)
    except OSError as exc:
        log.exception("The yt-dlp state could not be saved.")
        _unsaved_error = _code_for(exc)
    finally:
        if action != "check":
            in_use.release()
        _activity = "idle"


def _code_for(error: Exception) -> str:
    full = isinstance(error, OSError) and error.errno == errno.ENOSPC
    return "disk_full" if full else "update_failed"


def _check(state: State) -> dict[str, Any]:
    with _client() as client:
        release = _release(client, "yt-dlp")
    state.latest = release["info"]["version"]
    state.checked_at = utcnow()
    return release


def _update(state: State) -> None:
    release = _check(state)
    latest = release["info"]["version"]
    current = state.active if _usable(state.active) else None
    if _key(latest) <= _key(current or bundled_version()):
        return
    _install(latest, release)
    state.active, state.previous, state.rejected = latest, current, None


def _roll_back(state: State) -> None:
    state.rejected = state.active
    state.active = state.previous if _usable(state.previous) else None
    state.previous = None


def _prune(state: State) -> None:
    """Keep the version in use and the one before it."""
    for folder in _root().iterdir():
        if folder.is_dir() and folder.name not in (state.active, state.previous):
            shutil.rmtree(folder, ignore_errors=True)


def check_automatically() -> None:
    """Call this when the app starts. Does nothing unless the import module is on."""
    settings = config.load()
    state = _read()
    recent = (datetime.now(UTC) - AUTO_CHECK_INTERVAL).isoformat(timespec="seconds")
    if (
        not settings.updates.auto_check
        or not rights.youtube_import_enabled()
        or (state.checked_at or "") > recent
    ):
        return

    def check_then_update() -> None:
        _run("check")
        latest = _read().latest
        if (
            settings.updates.auto_download
            and latest
            and latest != state.rejected
            and _key(latest) > _key(status()["active"])
        ):
            try:
                start("update")
            except UpdateFailed as exc:
                log.info("yt-dlp is updated another time: %s", exc)

    global _activity
    with _starting:
        if _activity != "idle":
            return
        _activity = "checking"
    threading.Thread(target=check_then_update, name="ytdlp-check", daemon=True).start()


# --------------------------------------------------------------------------
# Installing
# --------------------------------------------------------------------------


def _client() -> httpx.Client:
    return httpx.Client(timeout=30)


def _release(client: httpx.Client, name: str, version: str | None = None) -> dict[str, Any]:
    response = client.get(f"{INDEX}/{name}/{version}/json" if version else f"{INDEX}/{name}/json")
    if response.status_code != 200:
        raise UpdateFailed("update_failed", f"PyPI answered with {response.status_code}.")
    release = response.json()
    _key(release["info"]["version"])
    return release


def _install(version: str, release: dict[str, Any]) -> None:
    global _activity
    staging = _root() / "staging"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        with _client() as client:
            _unpack(client, release, staging)
            ejs_version = _matching_ejs(staging / f"yt_dlp-{version}.dist-info" / "METADATA")
            _unpack(client, _release(client, "yt-dlp-ejs", ejs_version), staging)
        _activity = "testing"
        if not _is_intact(staging):
            raise UpdateFailed("update_bad_hash", "The unpacked files are not complete.")
        _self_test(staging, version, ejs_version)

        target = _root() / version
        shutil.rmtree(target, ignore_errors=True)
        os.replace(staging, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _unpack(client: httpx.Client, release: dict[str, Any], folder: Path) -> None:
    """Download the pure Python wheel of a release, check it, and unpack it."""
    wheel = next(
        (
            file
            for file in release["urls"]
            if file["packagetype"] == "bdist_wheel"
            and file["filename"].endswith("-none-any.whl")
            and not file["yanked"]
        ),
        None,
    )
    if wheel is None:
        raise UpdateFailed("update_failed", "There is no pure Python wheel.")
    address = urlsplit(wheel["url"])
    if (address.scheme, address.netloc) != ("https", FILE_HOST):
        raise UpdateFailed("update_failed", "Unexpected download address.")

    archive = folder / "download.whl"
    digest = hashlib.sha256()
    size = 0
    with client.stream("GET", wheel["url"]) as response, archive.open("wb") as file:
        if response.status_code != 200:
            raise UpdateFailed("update_failed", f"The download gave {response.status_code}.")
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > MAX_WHEEL_BYTES:
                raise UpdateFailed("update_failed", "The download is too large.")
            digest.update(chunk)
            file.write(chunk)
    if digest.hexdigest() != wheel["digests"]["sha256"]:
        raise UpdateFailed("update_bad_hash", "The SHA-256 of the download is wrong.")

    with zipfile.ZipFile(archive) as bundle:
        if sum(item.file_size for item in bundle.infolist()) > MAX_UNPACKED_BYTES:
            raise UpdateFailed("update_failed", "The package is too large.")
        bundle.extractall(folder)  # drops ".." and absolute paths by itself
    archive.unlink()


def _matching_ejs(metadata: Path) -> str:
    """yt-dlp works with exactly one version of its JavaScript part."""
    headers = Parser().parsestr(metadata.read_text(encoding="utf-8"), headersonly=True)
    for requirement in headers.get_all("Requires-Dist", []):
        if match := re.match(r"yt-dlp-ejs\s*==\s*([\d.]+)\s*;.*extra == .default.", requirement):
            return match[1]
    raise UpdateFailed("update_failed", "yt-dlp does not name its JavaScript part.")


def _self_test(folder: Path, version: str, ejs_version: str) -> None:
    async def test() -> dict[str, Any]:
        async with asyncio.timeout(SELF_TEST_TIMEOUT_S):
            return await run_worker("self_test", folder, library=folder)

    try:
        result = asyncio.run(test())
    except (WorkerError, TimeoutError) as exc:
        raise UpdateFailed("update_test_failed", str(exc) or "The test took too long.") from exc
    if (_key(result["version"]), _key(result["ejs"])) != (_key(version), _key(ejs_version)):
        raise UpdateFailed("update_test_failed", "Another version than expected was loaded.")
