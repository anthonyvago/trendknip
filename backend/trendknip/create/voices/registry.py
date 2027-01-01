"""Every voice that can read out a story. They are all made on this computer."""

from __future__ import annotations

import logging
from collections.abc import Collection, Sequence

from ... import config
from ..model import Language, Plan
from .base import SourceState, Voice, VoiceEngine, Wanted
from .system import SystemVoices

log = logging.getLogger(__name__)

#: The most natural first: that is the one the app takes by itself. An engine with voices
#: that are downloaded goes before those of the system.
ENGINES: list[VoiceEngine] = [SystemVoices()]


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
    """The voice of the user, or else the first one there is."""
    known = voices(language)
    voice = next((voice for voice in known if voice.id == voice_id), known[0] if known else None)
    if voice is None:
        return None
    prefix = voice.id.partition(":")[0]
    return next((engine, voice) for engine in ENGINES if engine.id == prefix)


def search(wanted: Wanted) -> tuple[list[Voice], dict[str, SourceState]]:
    """All voices for this, and how it is with each source."""
    everything = voices(wanted.language)
    states = {}
    for engine in ENGINES:
        ready = any(voice.id.startswith(f"{engine.id}:") for voice in everything)
        states[engine.id] = SourceState(ready, None if ready else "voice_none")
    found = [
        voice
        for voice in everything
        if wanted.gender in ("", voice.gender)
        and wanted.age in ("", voice.age)
        and wanted.search.lower()
        in " ".join((voice.name, voice.description, voice.accent, *voice.styles)).lower()
    ]
    return found, states


#: Words of the makers that fit a tone.
_TONES = {
    "funny": "upbeat lively casual funny playful excitable quirky cheerful humorous youthful",
    "scary": "deep gravelly breathy intense mysterious raspy dark whispery serious mature",
    "exciting": "excitable intense energetic lively upbeat confident hyped bright",
    "epic": "deep intense confident firm powerful",
    "sad": "soft gentle warm calm mature breathy",
    "warm": "warm soft gentle friendly smooth",
    "calm": "calm soft smooth relaxed even easy-going gentle",
    "factual": "informative clear knowledgeable professional firm",
}
_ALWAYS = "narrative story storytelling characters narration natural conversational"


def varied(
    found: Sequence[Voice], count: int, *, tone: str = "", favourites: Collection[str] = ()
) -> list[Voice]:
    """The favourites, then voices that fit and differ from each other, then the rest."""
    fitting = set(f"{_TONES.get(tone, '')} {_ALWAYS}".split())
    ranks = {voice.id: rank for rank, voice in enumerate(found)}

    left = sorted(found, key=lambda voice: voice.id not in favourites)
    chosen = [voice for voice in left if voice.id in favourites][:count]
    left = [voice for voice in left if voice.id not in favourites]
    seen: dict[tuple[str, str], int] = {}

    def note(voice: Voice) -> None:
        for trait in _traits(voice):
            seen[trait] = seen.get(trait, 0) + 1

    for voice in chosen:
        note(voice)
    while left and len(chosen) < count:

        def score(voice: Voice) -> float:
            words = set(" ".join(voice.styles).lower().split())
            same = sum(seen.get(trait, 0) for trait in _traits(voice)) / (len(chosen) + 1)
            # Those of the system sound like a machine, so they come last.
            here = 100 if voice.id.startswith(f"{SystemVoices.id}:") else 0
            return 2 * same - 0.6 * len(words & fitting) + ranks[voice.id] / 100 + here

        best = min(left, key=score)
        left.remove(best)
        chosen.append(best)
        note(best)
    return chosen


def tone_for(plan: Plan, kind: str) -> str:
    """What the list of voices is sorted for. ``kind`` is that of the plot."""
    if plan.kind != "story":
        return "warm"
    return plan.tone or ("factual" if kind in ("tips", "facts", "history") else "")


def _traits(voice: Voice) -> list[tuple[str, str]]:
    traits = [
        ("gender", voice.gender),
        ("age", voice.age),
        ("accent", voice.accent),
        ("source", voice.id.partition(":")[0]),
        *(("style", style) for style in voice.styles[:1]),
    ]
    return [trait for trait in traits if trait[1]]
