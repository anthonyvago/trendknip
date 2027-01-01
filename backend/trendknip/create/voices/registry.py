"""Every voice that can read out a story: of this computer, and of a company."""

from __future__ import annotations

import logging
from collections.abc import Collection, Sequence
from dataclasses import replace

from ... import config
from ..model import Language, Plan
from .base import ServiceState, Voice, VoiceEngine, VoiceError, VoiceService, Wanted
from .gemini import Gemini
from .system import SystemVoices

log = logging.getLogger(__name__)

#: On this computer, and free. The app only takes one of these by itself.
ENGINES: list[VoiceEngine] = [SystemVoices()]
#: They sound human, need a free key, and get the text.
SERVICES: list[VoiceService] = [Gemini()]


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


def service_of(voice_id: str) -> VoiceService | None:
    name = voice_id.partition(":")[0]
    return next((service for service in SERVICES if service.id == name), None)


def find(
    voice_id: str, language: Language, name: str = ""
) -> tuple[VoiceEngine | VoiceService, Voice] | None:
    """The voice of the user, or else the first one of this computer. That of a company is
    never replaced: the user would hear somebody else."""
    if service := service_of(voice_id):
        state = service.state()
        if not state.ready:
            raise VoiceError("The voice cannot be used.", state.error_code or "voice_no_key")
        return service, Voice(voice_id, name, language)
    known = voices(language)
    voice = next((voice for voice in known if voice.id == voice_id), known[0] if known else None)
    if voice is None:
        return None
    prefix = voice.id.partition(":")[0]
    return next((engine, voice) for engine in ENGINES if engine.id == prefix)


def search(wanted: Wanted) -> tuple[list[Voice], dict[str, ServiceState]]:
    """All voices for this, and how it is with each source."""
    found: list[Voice] = []
    states: dict[str, ServiceState] = {}
    for service in SERVICES:
        state = service.state()
        if state.ready:
            try:
                found += service.find(wanted)
            except VoiceError as exc:
                log.warning("No list of voices from %s (%s).", service.id, exc.code)
                state = replace(state, ready=False, error_code=exc.code)
        states[service.id] = state
    here = [
        voice
        for voice in voices(wanted.language)
        if wanted.gender in ("", voice.gender)
        and not wanted.age
        and wanted.search.lower() in voice.name.lower()
    ]
    states["system"] = ServiceState(bool(voices(wanted.language)))
    if not states["system"].ready:
        states["system"] = ServiceState(False, "voice_none")
    return found + here, states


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
            # Those of the computer sound like one, so they come last.
            here = 100 if service_of(voice.id) is None else 0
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


def natural(language: Language, tone: str, favourites: Collection[str]) -> Voice | None:
    """The voice that the app proposes when the user chose none: one of a service, when there
    is one. The user first hears which text goes where."""
    if not any(service.state().ready for service in SERVICES):
        return None
    found, _ = search(Wanted(language))
    found = [voice for voice in found if service_of(voice.id)]
    return next(iter(varied(found, 1, tone=tone, favourites=favourites)), None)


def _traits(voice: Voice) -> list[tuple[str, str]]:
    traits = [
        ("gender", voice.gender),
        ("age", voice.age),
        ("accent", voice.accent),
        ("source", voice.id.partition(":")[0]),
        *(("style", style) for style in voice.styles[:1]),
    ]
    return [trait for trait in traits if trait[1]]
