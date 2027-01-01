"""Asking a company for speech, with limits on everything."""

from __future__ import annotations

import base64
import binascii
import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import urlsplit

import httpx

from ... import config
from ...pipeline import ffmpeg
from .base import VoiceError

log = logging.getLogger(__name__)

_QUICK = httpx.Timeout(20, connect=10)
#: Speaking a long sentence.
_SLOW = httpx.Timeout(120, connect=10)
_MAX_ANSWER = 40_000_000
_MAX_SAMPLE = 10_000_000


def key_of(secret: str) -> str | None:
    """Only for the service itself. Another address behind the same name may do anything."""
    address = config.load().address_for(secret)
    if address != config.DEFAULT_ADDRESSES[secret]:
        return None
    return config.get_secret(secret, address)


def ask(
    method: str,
    address: str,
    *,
    headers: Mapping[str, str],
    params: Mapping[str, str | int] | None = None,
    content: dict[str, Any] | None = None,
) -> Any:
    """Never tried twice: speech could be paid for twice."""
    host = urlsplit(address).hostname
    try:
        with (
            httpx.Client(timeout=_SLOW if content else _QUICK, follow_redirects=False) as http,
            http.stream(
                method, address, headers=dict(headers), params=dict(params or {}), json=content
            ) as answer,
        ):
            body = _read(answer, _MAX_ANSWER)
            if answer.status_code not in (200, 201, 204):
                _refuse(answer.status_code, body)
            return json.loads(body or b"{}")
    except httpx.HTTPError as exc:
        # The text of the error can hold the address, and with it a key.
        log.warning("No answer from %s: %s", host, type(exc).__name__)
        raise VoiceError("The service cannot be reached.", "voice_offline") from None
    except ValueError as exc:
        raise VoiceError("The answer cannot be read.") from exc


def _refuse(status: int, body: bytes) -> NoReturn:
    text = body[:4000].decode("utf-8", "replace").lower()
    if any(w in text for w in ("subscription_required", "voice_access_denied", "free users")):
        raise VoiceError("The plan does not include this voice.", "voice_not_in_plan")
    if any(w in text for w in ("voice_limit_reached", "voice_limit_exceeded", "voice slots")):
        raise VoiceError("All places for voices are taken.", "voice_places_full")
    if status in (402, 429) or "quota" in text or "insufficient_credits" in text:
        raise VoiceError("The credit or limit is used up.", "voice_limit")
    if status in (401, 403) or "api_key_invalid" in text:
        raise VoiceError("The service refuses the key.", "voice_key_invalid")
    if status == 404 or "voice_not_found" in text:
        raise VoiceError("The service has no such voice.", "voice_missing")
    if any(word in text for word in ("safety", "policy", "moderation", "blocked")):
        raise VoiceError("The service will not read this out.", "voice_refused")
    if status >= 500:
        raise VoiceError(f"The service answered {status}.", "voice_offline")
    raise VoiceError(f"The service refused the request ({status}).")


def _read(answer: httpx.Response, limit: int) -> bytes:
    parts, size = [], 0
    for part in answer.iter_bytes():
        size += len(part)
        if size > limit:
            raise VoiceError("The answer is too large.")
        parts.append(part)
    return b"".join(parts)


def keep(encoded: Any, target: Path) -> None:
    """Write the sound of an answer, when it is one."""
    try:
        target.write_bytes(base64.b64decode(encoded, validate=True))
        if ffmpeg.probe(target).has_audio:
            return
    except (binascii.Error, ValueError, TypeError, ffmpeg.FFmpegError) as exc:
        raise VoiceError("There is no sound in the answer.") from exc
    raise VoiceError("There is no sound in the answer.")


def sample(address: str, hosts: frozenset[str], target: Path) -> None:
    """Fetch a free sample. The service names the address, so only its own servers count."""
    parts = urlsplit(address)
    if parts.scheme != "https" or parts.hostname not in hosts or parts.port not in (None, 443):
        raise VoiceError("The sample is at an unknown address.", "voice_missing")
    try:
        with (
            httpx.Client(timeout=_QUICK, follow_redirects=False) as http,
            http.stream("GET", address) as answer,
        ):
            if answer.status_code != 200:
                raise VoiceError("There is no sample.", "voice_missing")
            target.write_bytes(_read(answer, _MAX_SAMPLE))
    except httpx.HTTPError:
        raise VoiceError("The sample cannot be reached.", "voice_offline") from None
