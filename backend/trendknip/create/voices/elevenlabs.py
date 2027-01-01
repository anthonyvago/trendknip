"""The voices of ElevenLabs, with the key of the user.

Its own ready-made voices, and those of its library: made by voice actors who offer them there
for this. Voices that a user cloned, and those of famous people, are left out.
https://elevenlabs.io/docs/api-reference, read on 31 December 2026.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ... import config
from ...pipeline import ffmpeg
from .base import Age, ServiceState, Voice, VoiceError, Wanted
from .web import ask, keep, key_of

log = logging.getLogger(__name__)

SECRET = "elevenlabs_api_key"  # noqa: S105 - a name
MODEL = "eleven_v4"
SAMPLE_HOSTS = frozenset({"storage.googleapis.com", "api.elevenlabs.io", "api.us.elevenlabs.io"})
#: Of the library. The rest is a person who is known, or copied by a user.
_OFFERED = {"professional", "high_quality", "generated", "premade"}
_AGES: dict[str, Age] = {
    "young": "young",
    "middle_aged": "middle",
    "middle-aged": "middle",
    "old": "old",
}
_KEEP_S = 3600
_ID = re.compile(r"[A-Za-z0-9_-]{8,100}(?:/[A-Za-z0-9]{8,80})?")


class ElevenLabs:
    id = "elevenlabs"
    price_per_1000 = 0.08

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._kept: dict[tuple[Any, ...], tuple[float, Any]] = {}

    def state(self) -> ServiceState:
        try:
            key = key_of(SECRET)
        except config.SecretStorageError:
            return ServiceState(False, "keyring_unavailable")
        if not key:
            return ServiceState(False, "voice_no_key")
        return ServiceState(True, plan="free" if self._is_free(key) else "")

    def find(self, wanted: Wanted) -> list[Voice]:
        key = self._key()
        own = self._get(key, "/v2/voices", voice_type="default", page_size=100)
        found = [_own(given, wanted) for given in _list(own)]
        filters: dict[str, str | int] = {
            "language": wanted.language,
            "page_size": 100,
            "sort": "usage_character_count_1y",
        }
        if wanted.search:
            filters["search"] = wanted.search
        if wanted.gender:
            filters["gender"] = {"f": "female", "m": "male"}.get(wanted.gender, wanted.gender)
        if wanted.age:
            filters["age"] = "middle_aged" if wanted.age == "middle" else wanted.age
        free = self._is_free(key)
        library = _list(self._get(key, "/v1/shared-voices", **filters))
        found += [_shared(given, wanted) for given in library if not free]
        # The library knows more voices of the language itself than the service does.
        return sorted((voice for voice in found if voice), key=lambda voice: "/" not in voice.id)

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        key = self._key()
        name = voice.id.removeprefix(f"{self.id}:")
        if not _ID.fullmatch(name):
            raise VoiceError("This is not a voice of this service.", "voice_missing")
        if cancelled():
            raise ffmpeg.Cancelled("Cancelled.")
        own_id, _, owner = name.partition("/")
        content = {"text": text, "model_id": MODEL, "language_code": voice.language}

        def speak() -> Any:
            return ask(
                "POST",
                f"{_address()}/v1/text-to-speech/{own_id}/with-timestamps",
                headers={"xi-api-key": key},
                params={"output_format": "mp3_44100_128"},
                content=content,
            )

        try:
            answer = speak()
        except VoiceError as exc:
            if exc.code != "voice_missing" or not owner:
                raise
            # Some voices of the library have to be in the list of the user first. Nothing
            # was read out yet, so nothing is paid twice.
            ask(
                "POST",
                f"{_address()}/v1/voices/add/{owner}/{own_id}",
                headers={"xi-api-key": key},
                content={"new_name": (voice.name or "TrendKnip")[:80]},
            )
            answer = speak()
        keep(answer.get("audio_base64") if isinstance(answer, dict) else None, target)

    def _key(self) -> str:
        try:
            key = key_of(SECRET)
        except config.SecretStorageError as exc:
            raise VoiceError(str(exc), "keyring_unavailable") from exc
        if not key:
            raise VoiceError("There is no key.", "voice_no_key")
        return key

    def _is_free(self, key: str) -> bool:
        try:
            answer = self._get(key, "/v1/user/subscription")
        except VoiceError as exc:
            # A key can be made that may only read out.
            log.info("The plan of ElevenLabs is not known (%s).", exc.code)
            return False
        return isinstance(answer, dict) and answer.get("tier") == "free"

    def _get(self, key: str, path: str, **params: str | int) -> Any:
        """Kept for an hour, because the list is asked again with every change."""
        name = (hash(key), path, *sorted(params.items()))
        now = time.monotonic()
        with self._lock:
            kept = self._kept.get(name)
        if kept and now - kept[0] < _KEEP_S:
            if isinstance(kept[1], VoiceError):
                raise kept[1]
            return kept[1]
        answer: Any
        try:
            answer = ask("GET", f"{_address()}{path}", headers={"xi-api-key": key}, params=params)
        except VoiceError as exc:
            if exc.code == "voice_key_invalid" and path.endswith("subscription"):
                self._keep(name, now, exc)
            raise
        self._keep(name, now, answer)
        return answer

    def _keep(self, name: tuple[Any, ...], now: float, answer: Any) -> None:
        with self._lock:
            if len(self._kept) > 50:
                self._kept.clear()
            self._kept[name] = (now, answer)


def _address() -> str:
    return config.DEFAULT_ADDRESSES[SECRET]


def _list(answer: Any) -> list[dict[str, Any]]:
    found = answer.get("voices") if isinstance(answer, dict) else None
    return [item for item in found if isinstance(item, dict)] if isinstance(found, list) else []


def _text(value: Any, limit: int = 60) -> str:
    return " ".join(str(value).replace("_", " ").split())[:limit] if value else ""


def _voice(given: dict[str, Any], labels: dict[str, Any], own_id: str, wanted: Wanted) -> Voice:
    name, _, rest = _text(given.get("name"), 120).partition(" - ")
    gender = str(labels.get("gender", "")).lower()
    styles = [_text(labels.get(name), 30) for name in ("descriptive", "description", "use_case")]
    return Voice(
        f"elevenlabs:{own_id}",
        name[:60] or "ElevenLabs",
        wanted.language,
        "f" if gender == "female" else "m" if gender == "male" else "",
        description=_text(given.get("description"), 160) or rest,
        age=_AGES.get(str(labels.get("age", "")).lower(), ""),
        accent=_text(labels.get("accent"), 30),
        styles=tuple(style for style in styles if style),
        sample=str(given.get("preview_url") or ""),
    )


def _own(given: dict[str, Any], wanted: Wanted) -> Voice | None:
    if not _ID.fullmatch(own_id := str(given.get("voice_id"))):
        return None
    labels = given.get("labels")
    voice = _voice(given, labels if isinstance(labels, dict) else {}, own_id, wanted)
    seen = f"{voice.name} {voice.description} {voice.accent} {' '.join(voice.styles)}".lower()
    fits = (
        wanted.gender in ("", voice.gender)
        and wanted.age in ("", voice.age)
        and wanted.search.lower() in seen
    )
    return voice if fits else None


def _shared(given: dict[str, Any], wanted: Wanted) -> Voice | None:
    own_id = f"{given.get('voice_id')}/{given.get('public_owner_id')}"
    if given.get("category") not in _OFFERED or not _ID.fullmatch(own_id):
        return None
    # A voice with its own price would cost more than the app says.
    if given.get("fiat_rate") or (given.get("rate") or 1) > 1:
        return None
    return _voice(given, given, own_id, wanted)
