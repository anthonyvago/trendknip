"""Every voice that can read out a story. They are all on this computer."""

from __future__ import annotations

from ... import config
from ..model import Language
from .base import Voice, VoiceEngine
from .local import SETS
from .system import SystemVoices

#: The natural ones first. Those of the system sound like a machine, so they come last.
ENGINES: list[VoiceEngine] = [*SETS, SystemVoices()]


#: What videos of version 0.1 have: whatever voice of the computer came first.
FIRST_OF_SYSTEM = "system:"


def voices(language: Language | None = None) -> list[Voice]:
    return [
        voice
        for engine in ENGINES
        for voice in engine.voices()
        if language in (None, voice.language)
    ]


def is_gone(voice_id: str) -> bool:
    """A video that has this voice keeps it, and no new sentence can be said with it."""
    return config.OLD_VOICE.match(voice_id) is not None


def find(voice_id: str, language: Language) -> tuple[VoiceEngine, Voice] | None:
    """A voice by its id, and the engine that has it."""
    prefix = voice_id.partition(":")[0]
    if voice_id == FIRST_OF_SYSTEM:
        first = next((v for v in ENGINES[-1].voices() if v.language == language), None)
        return (ENGINES[-1], first) if first else None
    for engine in ENGINES:
        if engine.id == prefix:
            for voice in engine.voices():
                if voice.id == voice_id and voice.language == language:
                    return engine, voice
    return None
