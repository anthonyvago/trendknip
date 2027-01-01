"""The ready-made voices of Google Gemini, with the key of the user.

https://aistudio.google.com/docs/speech-generation, read on 31 December 2026.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from ... import config
from ...pipeline import ffmpeg
from .base import ServiceState, Voice, VoiceError, Wanted
from .web import ask, keep, key_of

MODEL = "gemini-3.8-flash-tts"
#: How it is read out. The model follows this and does not say it.
STYLE = "telling a gripping story to a friend, natural and lively, with short pauses"

#: Name, gender, and what Google calls its sound.
_VOICES = """
Sulafat f warm|Charon m informative|Leda f youthful|Puck m upbeat|Aoede f breezy|Fenrir m excitable
Achernar f soft|Enceladus m breathy|Kore f firm|Algieba m smooth|Gacrux f mature|Achird m friendly
Zephyr f bright|Algenib m gravelly|Vindemiatrix f gentle|Iapetus m clear|Laomedeia f upbeat
Orus m firm|Despina f smooth|Sadachbia m lively|Callirrhoe f easy-going|Umbriel m easy-going
Autonoe f bright|Zubenelgenubi m casual|Erinome f clear|Sadaltager m knowledgeable
Pulcherrima f forward|Rasalgethi m informative|Alnilam m firm|Schedar m even
"""


class Gemini:
    id = "gemini"
    #: 18 dollars for a million pieces of sound from 1 January 2027, 25 pieces a second, and
    #: about 15 characters a second.
    price_per_1000 = 0.03

    def state(self) -> ServiceState:
        try:
            key = key_of("gemini")
        except config.SecretStorageError:
            return ServiceState(False, "keyring_unavailable")
        return ServiceState(bool(key), None if key else "voice_no_key")

    def find(self, wanted: Wanted) -> list[Voice]:
        found = []
        for part in _VOICES.replace("\n", "|").split("|"):
            if not part:
                continue
            name, gender, style = part.split()
            fits = wanted.search.lower() in f"{name} {style}".lower()
            if fits and wanted.gender in ("", gender) and not wanted.age:
                found.append(
                    Voice(
                        f"{self.id}:{name}",
                        name,
                        wanted.language,
                        "f" if gender == "f" else "m",
                        description=style.capitalize(),
                        styles=(style,),
                    )
                )
        return found

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        key = key_of("gemini")
        if not key:
            raise VoiceError("There is no key.", "voice_no_key")
        if cancelled():
            raise ffmpeg.Cancelled("Cancelled.")
        said = {
            "type": "text",
            "text": text,
            "annotations": [{"type": "speech_metadata", "style": STYLE}],
        }
        answer = ask(
            "POST",
            f"{config.DEFAULT_ADDRESSES['gemini']}/v1beta/interactions",
            headers={"x-goog-api-key": key},
            content={
                "model": MODEL,
                "input": [{"type": "user_input", "content": [said]}],
                "response_format": {"type": "audio"},
                "generation_config": {
                    "speech_config": [{"voice": voice.id.removeprefix(f"{self.id}:")}]
                },
            },
        )
        keep(_sound_in(answer), target)


def _sound_in(answer: Any) -> Any:
    try:
        steps = answer["steps"] if "steps" in answer else answer["interaction"]["steps"]
        sounds = [
            block["data"]
            for step in steps
            for block in step.get("content") or []
            if block.get("type") == "audio"
        ]
    except (AttributeError, KeyError, TypeError) as exc:
        raise VoiceError("There is no sound in the answer.") from exc
    if not sounds:
        # Google says no by leaving the sound out.
        raise VoiceError("The service read nothing out.", "voice_refused")
    return sounds[-1]
