"""Fetching from the few servers that sources of pictures use, with limits on everything.

What a server answers decides where the next request would go. So an address only counts
when it is on the list of its source, and a redirect is never followed.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from ... import disk, files
from ...errors import is_disk_full
from ...pipeline import ffmpeg
from .base import Fetch, PictureError

log = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(20, connect=10)
#: Largest answer with details, and largest file.
MAX_ANSWER = 8_000_000
MAX_FILE = 300_000_000
#: However slowly a file comes in, a scene does not wait longer.
MAX_SECONDS = 180


def client(timeout: httpx.Timeout = TIMEOUT) -> httpx.Client:
    return httpx.Client(timeout=timeout, follow_redirects=False)


def is_allowed(address: str, hosts: Collection[str]) -> bool:
    try:
        parts = urlsplit(address)
        port = parts.port
    except ValueError:
        return False
    plain = parts.username is None and parts.password is None and port in (None, 443)
    return parts.scheme == "https" and plain and parts.hostname in hosts


def get_json(
    address: str,
    *,
    params: Mapping[str, str | int],
    headers: Mapping[str, str],
) -> Any:
    """The answer of an API. Raises :class:`PictureError` with a code for what went wrong."""
    try:
        with (
            client() as http,
            http.stream("GET", address, params=dict(params), headers=dict(headers)) as answer,
        ):
            _check(answer)
            return json.loads(_read(answer, MAX_ANSWER))
    except httpx.HTTPError as exc:
        # The text of the error can hold the address, and with it a key.
        log.warning("No answer from %s: %s", urlsplit(address).hostname, type(exc).__name__)
        raise PictureError("offline", "The website cannot be reached.", final=True) from None
    except ValueError as exc:
        raise PictureError("picture_failed", "The answer cannot be read.") from exc


def _check(answer: httpx.Response) -> None:
    status = answer.status_code
    if status in (401, 403):
        raise PictureError("stock_key_invalid", "The website refuses the key.", final=True)
    if status == 429:
        raise PictureError("stock_limit", "The key has no searches left for now.", final=True)
    if status != 200:
        raise PictureError("picture_failed", f"The website answered {status}.")


def _read(answer: httpx.Response, limit: int) -> bytes:
    parts, size = [], 0
    for part in answer.iter_bytes():
        size += len(part)
        if size > limit:
            raise PictureError("picture_failed", "The answer is too large.")
        parts.append(part)
    return b"".join(parts)


def download(
    address: str,
    hosts: Collection[str],
    target: Path,
    to: Fetch,
) -> Path:
    """Fetch a file to ``target``, which is complete or not there at all."""
    if not is_allowed(address, hosts):
        raise PictureError("picture_failed", "The file is at an unknown address.")
    begin = time.monotonic()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            files.atomic_path(target) as partial,
            client() as http,
            http.stream("GET", address) as answer,
            partial.open("wb") as handle,
        ):
            if answer.status_code != 200:
                raise PictureError("picture_failed", f"The website answered {answer.status_code}.")
            length = answer.headers.get("content-length", "")
            total = int(length) if length.isdigit() else 0
            if disk.missing(target.parent, max(total, 1)):
                raise PictureError("disk_full", "There is not enough free disk space.", final=True)
            size = 0
            for part in answer.iter_bytes():
                if to.cancelled():
                    raise ffmpeg.Cancelled("Cancelled.")
                size += len(part)
                if size > MAX_FILE or time.monotonic() - begin > MAX_SECONDS:
                    raise PictureError("picture_failed", "The file is too large or too slow.")
                handle.write(part)
                if total:
                    to.progress(min(1.0, size / total))
    except httpx.HTTPError as exc:
        log.warning("A file did not arrive: %s", type(exc).__name__)
        raise PictureError("offline", "The website cannot be reached.") from None
    except OSError as exc:
        if is_disk_full(exc):
            raise PictureError("disk_full", "The disk is full.", final=True) from exc
        raise
    return target
