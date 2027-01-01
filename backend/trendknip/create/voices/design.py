"""Voices made from a description, by a service with the key of the user.

What a service made is kept with the question, so the same question is never paid twice, also
not after closing the app.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import re
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ... import config, files, paths
from ...db import made_voice_store
from ...db.made_voice_store import MadeVoice
from ..model import Language
from . import web
from .base import VoiceError
from .elevenlabs import SECRET
from .gemini import MODEL as GEMINI_SPEAKS

log = logging.getLogger(__name__)

#: A preview that was paid for stays for as long as somebody may still choose it.
KEEP_S = 90 * 24 * 3600
#: Of a voice that Google makes: what its sample is likely to cost. Google names no price.
GEMINI_COST = 0.01


@dataclass(frozen=True)
class Places:
    """How many voices of the user fit in their plan."""

    used: int
    total: int


@dataclass(frozen=True)
class Preview:
    id: str
    sound: Path


class ElevenLabsDesign:
    """https://elevenlabs.io/docs/api-reference/text-to-voice/design"""

    id = "elevenlabs"
    previews = 3
    #: The preview says a text of the user.
    says_text = True
    knows_price = True

    def cost(self, text: str) -> float:
        # All three together cost the characters of the text once.
        return round(len(text) * 0.08 / 1000, 4)

    def _headers(self) -> dict[str, str]:
        return {"xi-api-key": _key(SECRET)}

    def places(self) -> Places | None:
        try:
            answer = web.ask(
                "GET",
                f"{config.DEFAULT_ADDRESSES[SECRET]}/v1/user/subscription",
                headers=self._headers(),
            )
            return Places(int(answer["voice_slots_used"]), int(answer["voice_limit"]))
        except (VoiceError, KeyError, TypeError, ValueError):
            return None  # the key may not read this; the service itself says when it is full

    def make(self, description: str, language: Language, text: str) -> list[dict[str, Any]]:
        answer = web.ask(
            "POST",
            f"{config.DEFAULT_ADDRESSES[SECRET]}/v1/text-to-voice/design",
            headers=self._headers(),
            content={"voice_description": description, "text": text, "model_id": "eleven_ttv_v4"},
        )
        return [
            {"own_id": str(one["generated_voice_id"]), "sound": one["audio_base_64"]}
            for one in _list_in(answer, "previews")
        ]

    def keep(self, own_id: str, name: str, description: str) -> str:
        answer = web.ask(
            "POST",
            f"{config.DEFAULT_ADDRESSES[SECRET]}/v1/text-to-voice",
            headers=self._headers(),
            content={
                "voice_name": name,
                "voice_description": description,
                "generated_voice_id": own_id,
            },
        )
        return _id_in(answer, "voice_id")

    def delete(self, own_id: str) -> None:
        web.ask(
            "DELETE",
            f"{config.DEFAULT_ADDRESSES[SECRET]}/v1/voices/{own_id}",
            headers=self._headers(),
        )


class GeminiDesign:
    """https://aistudio.google.com/docs/voice-design. One voice at a time, which Google keeps
    until it was not used for a year."""

    id = "gemini"
    previews = 1
    says_text = False
    knows_price = False

    def cost(self, text: str) -> float:
        return GEMINI_COST

    def _address(self) -> str:
        return f"{config.DEFAULT_ADDRESSES['gemini']}/v1beta/voices"

    def _headers(self) -> dict[str, str]:
        return {"x-goog-api-key": _key("gemini")}

    def places(self) -> Places | None:
        return None

    def make(self, description: str, language: Language, text: str) -> list[dict[str, Any]]:
        voice = {
            "model": GEMINI_SPEAKS,
            "type": "prompted",
            "display_name": "TrendKnip",
            "language_code": {"en": "en-US", "nl": "nl-NL"}[language],
            "prompted": {"input": description},
        }
        answer = web.ask(
            "POST",
            self._address(),
            headers=self._headers(),
            content={"store": True, "voice": voice},
        )
        if isinstance(answer, dict) and isinstance(answer.get("voice"), dict):
            answer = answer["voice"]
        own_id = _id_in(answer, "id")
        sound = answer.get("sample_audio")
        return [{"own_id": own_id, "sound": sound.get("data") if isinstance(sound, dict) else None}]

    def keep(self, own_id: str, name: str, description: str) -> str:
        return own_id  # it is kept already

    def delete(self, own_id: str) -> None:
        web.ask("DELETE", f"{self._address()}/{own_id}", headers=self._headers())


Service = ElevenLabsDesign | GeminiDesign
SERVICES: dict[str, Service] = {"elevenlabs": ElevenLabsDesign(), "gemini": GeminiDesign()}


def _key(secret: str) -> str:
    try:
        key = web.key_of(secret)
    except config.SecretStorageError as exc:
        raise VoiceError(str(exc), "keyring_unavailable") from exc
    if not key:
        raise VoiceError("There is no key.", "voice_no_key")
    return key


#: What goes into an address or is stored.
_OWN_ID = re.compile(r"[A-Za-z0-9_-]{4,100}")


def _id_in(answer: Any, name: str) -> str:
    own_id = answer.get(name) if isinstance(answer, dict) else None
    # Google can write "voices/voice_...".
    own_id = str(own_id or "").rpartition("/")[2]
    if not _OWN_ID.fullmatch(own_id):
        raise VoiceError("There is no voice in the answer.")
    return own_id


def _list_in(answer: Any, name: str) -> list[dict[str, Any]]:
    found = answer.get(name) if isinstance(answer, dict) else None
    good = [
        one
        for one in found or []
        if isinstance(one, dict) and _OWN_ID.fullmatch(str(one.get("generated_voice_id")))
    ]
    if not good:
        raise VoiceError("There is no voice in the answer.")
    return good


# --------------------------------------------------------------------------
# Previews
# --------------------------------------------------------------------------

_making = threading.Lock()


def folder() -> Path:
    return paths.root() / "voice-previews"


def _name_of(service: str, description: str, language: str, text: str, turn: int) -> str:
    question = json.dumps([service, description, language, text, turn])
    return hashlib.sha256(question.encode()).hexdigest()[:24]


def made_before(
    service: Service, description: str, language: Language, text: str, turn: int = 0
) -> list[Preview] | None:
    """What this question gave before. None when it was not asked yet."""
    place = folder() / _name_of(service.id, description, language, text, turn)
    if not (place / "voices.json").is_file():
        return None
    given = json.loads((place / "voices.json").read_text("utf-8"))
    count = len(given["own_ids"])
    return [Preview(f"{place.name}-{n}", place / f"{n}.sound") for n in range(count)]


def make(
    service: Service, description: str, language: Language, text: str, turn: int = 0
) -> list[Preview]:
    """Ask the service, or give what it gave before. ``turn`` asks for others with the same
    words. Only for what the user said yes to."""
    with _making:  # a second press of the button waits, and then finds the answer
        known = made_before(service, description, language, text, turn)
        if known is not None:
            return known
        folder().mkdir(parents=True, exist_ok=True)
        found = service.make(description, language, text)
        place = folder() / _name_of(service.id, description, language, text, turn)
        partial = folder() / f"{place.name}.part"
        files.remove_folder(partial)
        partial.mkdir()
        own_ids: list[str] = []
        for one in found:
            try:
                web.keep(one["sound"], partial / f"{len(own_ids)}.sound")
            except VoiceError:
                log.warning("A preview of %s has no sound.", service.id)
                continue
            own_ids.append(one["own_id"])
        if not own_ids:
            files.remove_folder(partial)
            raise VoiceError("There is no sound in the answer.")
        content = {
            "service": service.id,
            "description": description,
            "language": language,
            "own_ids": own_ids,
        }
        (partial / "voices.json").write_text(json.dumps(content), "utf-8")
        partial.replace(place)
    return made_before(service, description, language, text, turn) or []


_PREVIEW = re.compile(r"(?P<name>[0-9a-f]{24})-(?P<number>\d)")


def _find(preview_id: str) -> tuple[dict[str, Any], int, Path]:
    match = _PREVIEW.fullmatch(preview_id)
    place = folder() / match["name"] if match else None
    if match is None or place is None or not (place / "voices.json").is_file():
        raise VoiceError("There is no such preview.", "voice_missing")
    given = json.loads((place / "voices.json").read_text("utf-8"))
    number = int(match["number"])
    if number >= len(given["own_ids"]):
        raise VoiceError("There is no such preview.", "voice_missing")
    return given, number, place / f"{number}.sound"


def sound_of(preview_id: str) -> Path:
    return _find(preview_id)[2]


def keep(preview_id: str, name: str, place_sample: Callable[[str, str], Path]) -> MadeVoice:
    """Make a preview a voice of the user, with its sound as the sample."""
    given, number, sound = _find(preview_id)
    service = SERVICES[given["service"]]
    with _making:
        kept: dict[str, str] = given.get("kept", {})
        known = {voice.voice_id: voice for voice in made_voice_store.list_all()}
        if (voice_id := kept.get(str(number))) in known:
            return known[voice_id]
        own_id = service.keep(given["own_ids"][number], name, given["description"])
        voice = made_voice_store.add(
            MadeVoice(f"{service.id}:{own_id}", name, given["description"], given["language"])
        )
        given["kept"] = {**kept, str(number): voice.voice_id}
        files.write_text(sound.parent / "voices.json", json.dumps(given))
    sample = place_sample(voice.voice_id, voice.language)
    with files.atomic_path(sample) as temporary:
        shutil.copyfile(sound, temporary)
    return voice


def delete(voice: MadeVoice) -> None:
    """At the service too, so its place is free. Videos that were made with it stay."""
    service_id, _, own_id = voice.voice_id.partition(":")
    try:
        SERVICES[service_id].delete(own_id)
    except VoiceError as exc:
        if exc.code != "voice_missing":  # the user deleted it there already
            raise
    made_voice_store.delete(voice.id)


def clean_up() -> None:
    now = time.time()
    for place in folder().glob("*"):
        with contextlib.suppress(OSError):
            if now - place.stat().st_mtime > KEEP_S or place.suffix == ".part":
                files.remove_folder(place)
