"""Voices for videos from a prompt: the list, listening, and another voice afterwards."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import config, files, paths
from ..create import project, stories
from ..create.maker import maker
from ..create.model import ComputerVoice, Creation, Language, Video
from ..create.voices import registry, web
from ..create.voices.base import Voice, VoiceError, Wanted
from ..create.voices.elevenlabs import SAMPLE_HOSTS
from ..security import Security
from ..threads import run_in
from ..threads import voices as voice_threads
from .create import SAMPLES, CreationOut, _change, _get, _video
from .errors import api_error

router = APIRouter(prefix="/api/create", tags=["create"])
media = APIRouter(tags=["create"])


class VoiceOut(BaseModel):
    id: str
    source: str
    name: str
    description: str
    language: Language
    gender: str
    age: str
    accent: str
    styles: list[str]
    paid: bool
    #: US dollars for 1000 characters, about.
    price_per_1000: float | None
    #: Free to play. None when making one costs ``sample_cost``.
    sample_url: str | None
    sample_cost: float | None


class SourceOut(BaseModel):
    id: str
    ready: bool
    error_code: str | None
    needs_key: bool
    costs: bool
    count: int
    #: ElevenLabs: "free" may not be used for videos that earn money.
    plan: str


class VoicesOut(BaseModel):
    voices: list[VoiceOut]
    total: int
    sources: list[SourceOut]


@router.get("/voices")
async def list_voices(
    request: Request,
    language: Language = "en",
    limit: int = Query(default=10, ge=1, le=100),
    tone: str = Query(default="", max_length=20),
    gender: Literal["", "f", "m"] = "",
    age: Literal["", "young", "middle", "old"] = "",
    search: str = Query(default="", max_length=60),
) -> VoicesOut:
    security: Security = request.app.state.security

    def look() -> VoicesOut:
        wanted = Wanted(language, gender, age, search.strip())
        found, states = registry.search(wanted)
        chosen = registry.varied(
            found, limit, tone=tone, favourites=config.load().create.favourite_voices
        )
        _remember(chosen)
        counts = [voice.id.partition(":")[0] for voice in found]
        return VoicesOut(
            voices=[_voice_out(voice, security) for voice in chosen],
            total=len(found),
            sources=[
                SourceOut(
                    id=name,
                    ready=state.ready,
                    error_code=state.error_code,
                    needs_key=name != "system",
                    costs=name != "system",
                    count=counts.count(name),
                    plan=state.plan,
                )
                for name, state in states.items()
            ],
        )

    return await run_in(voice_threads, look)


#: Where the free samples of the voices that were shown are, and what those voices are called.
_shown: dict[tuple[str, str], Voice] = {}
_MOST_SHOWN = 5000


def _remember(found: list[Voice]) -> None:
    if len(_shown) > _MOST_SHOWN:
        _shown.clear()
    _shown.update({(voice.id, voice.language): voice for voice in found})


def _sample_file(voice_id: str, language: str) -> Path:
    name = hashlib.sha256(f"{voice_id} {language}".encode()).hexdigest()[:24]
    return paths.creations_dir() / "samples" / f"{name}.sound"


def _sample_url(voice: Voice, security: Security) -> str:
    return security.sign(f"/media/create/sample/{voice.language}/{voice.id}")


def _voice_out(voice: Voice, security: Security) -> VoiceOut:
    service = registry.service_of(voice.id)
    price = service.price_per_1000 if service else None
    costs = None
    if price and not voice.sample and not _sample_file(voice.id, voice.language).is_file():
        costs = round(max(0.001, price * len(SAMPLES[voice.language]) / 1000), 3)
    return VoiceOut(
        id=voice.id,
        source=voice.id.partition(":")[0],
        name=voice.name,
        description=voice.description,
        language=voice.language,
        gender=voice.gender,
        age=voice.age,
        accent=voice.accent,
        styles=list(voice.styles),
        paid=service is not None,
        price_per_1000=price,
        sample_url=None if costs else _sample_url(voice, security),
        sample_cost=costs,
    )


@media.get("/media/create/sample/{language}/{voice_id:path}")
async def play_sample(language: Language, voice_id: str) -> FileResponse:
    """Never costs anything: a sample that has to be paid is not made here."""

    def make() -> Path:
        file = _sample_file(voice_id, language)
        if file.is_file():
            return file
        voice = _shown.get((voice_id, language))
        with files.atomic_path(file) as temporary:
            if registry.service_of(voice_id) is None:
                _say(voice_id, language, SAMPLES[language], temporary)
            elif voice and voice.sample:
                web.sample(voice.sample, SAMPLE_HOSTS, temporary)
            else:
                raise VoiceError("There is no sample.", "voice_missing")
        return file

    return await _sound(make)


def _say(voice_id: str, language: Language, text: str, target: Path) -> None:
    known = _shown.get((voice_id, language))
    found = registry.find(voice_id, language, known.name if known else "")
    if found is None or found[1].id != voice_id:
        raise VoiceError("There is no such voice.", "voice_missing")
    engine, voice = found
    engine.say(text, voice, target, lambda: False)


async def _sound(make: Callable[[], Path]) -> FileResponse:
    try:
        file = await run_in(voice_threads, make)
        with file.open("rb") as opened:
            is_wave = opened.read(4) == b"RIFF"
    except VoiceError as exc:
        raise _refusal(exc) from exc
    return FileResponse(file, media_type="audio/wav" if is_wave else "audio/mpeg")


def _refusal(exc: VoiceError) -> Exception:
    return api_error(404 if exc.code == "voice_missing" else 502, exc.code, str(exc))


class SampleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice_id: str = Field(max_length=200)
    language: Language
    #: The user saw what it costs. Nothing is asked without it.
    accepted: bool = False


class SampleOut(BaseModel):
    sample_url: str


@router.post("/voices/sample")
async def pay_sample(payload: SampleIn, request: Request) -> SampleOut:
    """Let a company read out the sample text once. It is kept."""
    security: Security = request.app.state.security

    def make() -> SampleOut:
        file = _sample_file(payload.voice_id, payload.language)
        if not file.is_file():
            if registry.service_of(payload.voice_id) and not payload.accepted:
                raise api_error(409, "costs_money", "The user did not agree to the costs.")
            with files.atomic_path(file) as temporary:
                _say(payload.voice_id, payload.language, SAMPLES[payload.language], temporary)
        voice = Voice(payload.voice_id, "", payload.language)
        return SampleOut(sample_url=_sample_url(voice, security))

    try:
        return await run_in(voice_threads, make)
    except VoiceError as exc:
        raise _refusal(exc) from exc


# --------------------------------------------------------------------------
# Another voice for a video that was made
# --------------------------------------------------------------------------


class ChosenVoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(max_length=200)
    speed: float = Field(default=1.0, ge=0.8, le=1.3)


class SpeakIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice: ChosenVoice
    #: Every video of the prompt that has a story.
    all: bool = False


@router.post("/{creation_id}/videos/{video_id}/speak")
async def speak(creation_id: str, video_id: str, payload: SpeakIn, request: Request) -> CreationOut:
    def change(creation: Creation) -> None:
        video = _video(creation, video_id)
        chosen = [v for v in creation.videos if v.story] if payload.all else [video]
        _check_free(chosen)
        voice = _computer_voice(payload.voice, creation.plan.language)
        maker.speak(creation, chosen, voice)

    return await _change(creation_id, request, change)


def _check_free(chosen: list[Video]) -> None:
    if any(video.story is None for video in chosen):
        raise api_error(409, "story_missing", "The story is not written yet.")
    if any(maker.is_busy_with(video.id) for video in chosen):
        raise api_error(409, "video_busy", "This video is being made.")


def _computer_voice(given: ChosenVoice, language: Language) -> ComputerVoice:
    try:
        found = registry.find(given.id, language)
    except VoiceError as exc:
        raise api_error(409, exc.code, str(exc)) from exc
    if found is None or (given.id and found[1].id != given.id):
        raise api_error(404, "voice_missing", "There is no such voice.")
    known = _shown.get((given.id, language))
    name = known.name if known else found[1].name
    return ComputerVoice(id=found[1].id, name=name[:80], speed=given.speed)


@router.post("/{creation_id}/videos/{video_id}/speak/undo")
async def undo_speak(creation_id: str, video_id: str, request: Request) -> CreationOut:
    def change(creation: Creation) -> None:
        video = _video(creation, video_id)
        _check_free([video])
        maker.undo_voice(creation, video)

    return await _change(creation_id, request, change)


class HearIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice_id: str = Field(max_length=200)


@router.post("/{creation_id}/videos/{video_id}/sample")
async def hear_story(creation_id: str, video_id: str, payload: HearIn) -> FileResponse:
    """The first sentence of this story, in a voice that is free."""

    def make() -> Path:
        creation = _get(creation_id)
        video = _video(creation, video_id)
        if video.story is None:
            raise api_error(409, "story_missing", "The story is not written yet.")
        if registry.service_of(payload.voice_id):
            raise api_error(409, "costs_money", "This voice costs money.")
        text = stories.sentences_of(video.story.scenes[0].text)[0]
        name = hashlib.sha256(f"{payload.voice_id} {text}".encode()).hexdigest()[:24]
        file = project.folder_of(creation.id) / video.id / f"hear-{name}.wav"
        if not file.is_file():
            file.parent.mkdir(parents=True, exist_ok=True)
            with files.atomic_path(file) as temporary:
                _say(payload.voice_id, creation.plan.language, text, temporary)
        return file

    return await _sound(make)
