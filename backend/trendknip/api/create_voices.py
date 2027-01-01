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
from ..create.voices import registry
from ..create.voices.base import Voice, VoiceError, Wanted
from ..security import Security
from ..threads import run_in
from ..threads import voices as voice_threads
from .create import SAMPLES, CreationOut, _change, _get, _video, check_notice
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
    sample_url: str


class SourceOut(BaseModel):
    id: str
    ready: bool
    error_code: str | None
    needs_key: bool
    count: int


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
                    count=counts.count(name),
                )
                for name, state in states.items()
            ],
        )

    return await run_in(voice_threads, look)


#: What the voices that were shown are called.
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
        sample_url=_sample_url(voice, security),
    )


@media.get("/media/create/sample/{language}/{voice_id:path}")
async def play_sample(language: Language, voice_id: str) -> FileResponse:
    """A text of the app. It is made when the user listens, and kept."""

    def make() -> Path:
        file = _sample_file(voice_id, language)
        if not file.is_file():
            with files.atomic_path(file) as temporary:
                _say(voice_id, language, SAMPLES[language], temporary)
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
        check_notice(config.load(), payload.voice.id)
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
    """The first sentence of this story."""

    def make() -> Path:
        creation = _get(creation_id)
        video = _video(creation, video_id)
        if video.story is None:
            raise api_error(409, "story_missing", "The story is not written yet.")
        check_notice(config.load(), payload.voice_id)
        text = stories.sentences_of(video.story.scenes[0].text)[0]
        name = hashlib.sha256(f"{payload.voice_id} {text}".encode()).hexdigest()[:24]
        file = project.folder_of(creation.id) / video.id / f"hear-{name}.wav"
        if not file.is_file():
            file.parent.mkdir(parents=True, exist_ok=True)
            with files.atomic_path(file) as temporary:
                _say(payload.voice_id, creation.plan.language, text, temporary)
        return file

    return await _sound(make)
