"""Every engine that can read out a story, the most natural first."""

from __future__ import annotations

from ..model import Language
from .base import Voice, VoiceEngine
from .system import SystemVoices

ENGINES: list[VoiceEngine] = [SystemVoices()]


def voices(language: Language | None = None) -> list[Voice]:
    return [
        voice
        for engine in ENGINES
        for voice in engine.voices()
        if language in (None, voice.language)
    ]


def find(voice_id: str, language: Language) -> tuple[VoiceEngine, Voice] | None:
    """The voice of the user, or else the first one of the language."""
    known = voices(language)
    voice = next((voice for voice in known if voice.id == voice_id), known[0] if known else None)
    if voice is None:
        return None
    name = voice.id.partition(":")[0]
    return next((engine, voice) for engine in ENGINES if engine.id == name)
