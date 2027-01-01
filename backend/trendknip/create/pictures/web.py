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
from typing import Any, NoReturn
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
    ai: bool = False,
) -> Any:
    """The answer of an API. Raises :class:`PictureError` with a code for what went wrong."""
    try:
        with (
            client() as http,
            http.stream("GET", address, params=dict(params), headers=dict(headers)) as answer,
        ):
            if ai and answer.status_code != 200:
                # A file that was there is gone after some days.
                if answer.status_code in (404, 410):
                    raise PictureError("picture_missing", "The service has thrown it away.")
                _refuse(answer.status_code, _read(answer, MAX_ANSWER))
            _check(answer)
            return json.loads(_read(answer, MAX_ANSWER))
    except httpx.HTTPError as exc:
        # The text of the error can hold the address, and with it a key.
        log.warning("No answer from %s: %s", urlsplit(address).hostname, type(exc).__name__)
        raise PictureError("offline", "The website cannot be reached.", final=True) from None
    except ValueError as exc:
        raise PictureError("picture_failed", "The answer cannot be read.") from exc


MAX_PICTURE_ANSWER = 40_000_000


def post_json(
    address: str, content: dict[str, Any], *, headers: Mapping[str, str], timeout_s: float = 200
) -> Any:
    """Ask an AI service for something. Never tried twice: it could be paid for twice."""
    try:
        with (
            client(httpx.Timeout(timeout_s, connect=10)) as http,
            http.stream("POST", address, json=content, headers=dict(headers)) as answer,
        ):
            if answer.status_code != 200:
                _refuse(answer.status_code, _read(answer, MAX_ANSWER))
            return json.loads(_read(answer, MAX_PICTURE_ANSWER))
    except httpx.ConnectError:
        raise PictureError("offline", "The service cannot be reached.", final=True) from None
    except httpx.HTTPError as exc:
        log.warning("No answer from %s: %s", urlsplit(address).hostname, type(exc).__name__)
        raise PictureError("ai_unreachable", "The service gave no answer.") from None
    except ValueError as exc:
        raise PictureError("ai_bad_answer", "The answer cannot be read.") from exc


def _refuse(status: int, body: bytes) -> NoReturn:
    text = body[:4000].decode("utf-8", "replace").lower()
    if status in (401, 403) or "api_key_invalid" in text:
        if "verif" in text:
            raise PictureError("ai_image_unverified", "The account is not verified.", final=True)
        raise PictureError("ai_bad_key", "The service refuses the key.", final=True)
    if status in (402, 429):
        raise PictureError("ai_rate_limited", "The limit or credit is used up.", final=True)
    if status == 404:
        raise PictureError("ai_model_missing", "The service has no such model.", final=True)
    if status == 400 and any(
        word in text for word in ("moderation", "safety", "policy", "blocked")
    ):
        raise PictureError("picture_refused", "The service will not make this picture.")
    if status >= 500 or 300 <= status < 400:
        raise PictureError("ai_unreachable", f"The service answered {status}.")
    raise PictureError("ai_bad_answer", f"The service refused the request ({status}).")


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


def _final_address(address: str, hosts: Collection[str], headers: Mapping[str, str]) -> str:
    """Google can send a download on to another of its servers, which gets no key."""
    with client() as http, http.stream("GET", address, headers=dict(headers)) as answer:
        if not 300 <= answer.status_code < 400:
            return address
        moved = str(answer.url.join(answer.headers.get("location", "")))
    host = urlsplit(moved).hostname or ""
    if host in hosts or host.endswith((".googleapis.com", ".googleusercontent.com")):
        return moved
    raise PictureError("picture_failed", "The file is at an unknown address.")


def download(
    address: str,
    hosts: Collection[str],
    target: Path,
    to: Fetch,
    *,
    headers: Mapping[str, str] | None = None,
    moves: bool = False,
) -> Path:
    """Fetch a file to ``target``, which is complete or not there at all."""
    if not is_allowed(address, hosts):
        raise PictureError("picture_failed", "The file is at an unknown address.")
    begin = time.monotonic()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if moves:
            final = _final_address(address, hosts, headers or {})
            if urlsplit(final).hostname not in hosts:
                headers = None
            address, hosts = final, [urlsplit(final).hostname or ""]
            if not is_allowed(address, hosts):
                raise PictureError("picture_failed", "The file is at an unknown address.")
        with (
            files.atomic_path(target) as partial,
            client() as http,
            http.stream("GET", address, headers=dict(headers or {})) as answer,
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
