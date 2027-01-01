"""Voices for videos from a prompt: the list, listening, and another voice afterwards."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import config, files, models, paths
from ..create import readings, speech
from ..create.maker import maker
from ..create.model import ComputerVoice, Creation, Language, Video
from ..create.voices import fetching, registry
from ..create.voices.base import Voice, VoiceEngine, VoiceError
from ..create.voices.fetching import fetcher
from ..create.voices.local import SETS, LocalVoices, set_of
from ..security import Security
from ..threads import run_in
from ..threads import voices as voice_threads
from .create import CreationOut, _change, _get, _video, need_voices, remember_voice
from .errors import api_error

router = APIRouter(prefix="/api/create", tags=["create"])
media = APIRouter(tags=["create"])

#: Every voice of a set says this in a file that comes with the app.
SAMPLES: dict[Language, str] = {
    "en": "The door had no handle. But when she knocked, somebody said her name.",
    "nl": "De deur had geen klink. Maar toen ze klopte, zei iemand haar naam.",
}
SAMPLES_FOLDER = Path(registry.__file__).parent / "samples"


class VoiceOut(BaseModel):
    id: str
    #: The set that it is in, or ``system``.
    source: str
    name: str
    language: Language
    gender: str
    accent: str
    styles: list[str]
    sample_url: str


class SetOut(BaseModel):
    id: str
    model_id: str
    size_bytes: int
    #: ``away``: deleted, or the app may not get it by itself.
    state: fetching.State
    progress: float
    #: With ``no_space``.
    needed_bytes: int | None
    free_bytes: int | None
    #: Its licence has rules, which the user has to see and accept before the first use.
    needs_terms: bool
    accepted: bool


class SetsOut(BaseModel):
    #: The app gets them by itself, see ``settings.create.auto_voices``.
    automatic: bool
    sets: list[SetOut]


@router.get("/voices")
async def list_voices(request: Request, language: Language = "en") -> list[VoiceOut]:
    """Every voice, the natural ones first and those of the computer itself last."""
    security: Security = request.app.state.security

    def look() -> list[VoiceOut]:
        return [_voice_out(voice, security) for voice in registry.voices(language)]

    return await asyncio.to_thread(look)


def _voice_out(voice: Voice, security: Security) -> VoiceOut:
    return VoiceOut(
        id=voice.id,
        source=voice.id.partition(":")[0],
        name=voice.name,
        language=voice.language,
        gender=voice.gender,
        accent=voice.accent,
        styles=list(voice.styles),
        sample_url=security.sign(f"/media/create/sample/{voice.language}/{voice.id}"),
    )


def _sets_out() -> SetsOut:
    return SetsOut(automatic=config.load().create.auto_voices, sets=[_set_out(one) for one in SETS])


def _set_out(one: LocalVoices) -> SetOut:
    status = fetcher.status(one)
    return SetOut(
        id=one.id,
        model_id=one.model_id,
        size_bytes=models.MODELS[one.model_id].size_bytes,
        state=status.state,
        progress=round(status.progress, 4),
        needed_bytes=status.space.needed_bytes if status.space else None,
        free_bytes=status.space.free_bytes if status.space else None,
        needs_terms=one.needs_terms,
        accepted=not fetching.terms_missing(one),
    )


@router.get("/voice-sets")
async def list_sets() -> SetsOut:
    """Which sets are there, and how far the others are."""
    return await asyncio.to_thread(_sets_out)


class SetsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[str] = Field(min_length=1, max_length=10)


async def _with_sets(payload: SetsIn, work: Callable[[list[str]], None]) -> SetsOut:
    if set(payload.ids) - {one.id for one in SETS}:
        raise api_error(404, "voice_missing", "There is no such set.")

    def run() -> SetsOut:
        work(payload.ids)
        return _sets_out()

    return await asyncio.to_thread(run)


@router.post("/voice-sets", status_code=202)
async def ask_for_sets(payload: SetsIn) -> SetsOut:
    """The user wants these sets, also when they deleted them before."""
    return await _with_sets(payload, fetching.ask_for)


@router.post("/voice-sets/first", status_code=202)
async def put_set_first(payload: SetsIn) -> SetsOut:
    """The user looks at a voice of a set that is on its way. One that is away stays away."""

    def first(ids: list[str]) -> None:
        for one in reversed(ids):
            if fetching.may_fetch(one):
                fetcher.put_first(one)

    return await _with_sets(payload, first)


@router.post("/voice-sets/terms")
async def accept_terms(payload: SetsIn) -> SetsOut:
    """The user saw the rules of these sets and agrees."""
    return await _with_sets(payload, fetching.accept_terms)


def shipped_sample(voice: Voice) -> Path:
    return SAMPLES_FOLDER / f"{voice.id.replace(':', '-').replace('/', '-')}.m4a"


@media.get("/media/create/sample/{language}/{voice_id:path}")
async def play_sample(language: Language, voice_id: str) -> FileResponse:
    """A text of the app. For a voice of the computer it is made when the user listens."""

    def make() -> Path:
        engine, voice = _find(voice_id, language)
        if set_of(voice.id):
            return shipped_sample(voice)
        name = hashlib.sha256(f"{voice_id} {language}".encode()).hexdigest()[:24]
        file = paths.creations_dir() / "samples" / f"{name}.wav"
        if not file.is_file():
            with files.atomic_path(file) as temporary:
                engine.say(SAMPLES[language], voice, temporary, lambda: False)
        return file

    return await _sound(make)


def _find(voice_id: str, language: Language) -> tuple[VoiceEngine, Voice]:
    found = registry.find(voice_id, language)
    if found is None:
        raise VoiceError("There is no such voice.", "voice_missing")
    return found


async def _sound(make: Callable[[], Path]) -> FileResponse:
    try:
        file = await run_in(voice_threads, make)
    except VoiceError as exc:
        statuses = {"voice_missing": 404, "voice_model_missing": 409, "voice_terms_required": 409}
        raise api_error(statuses.get(exc.code, 502), exc.code, str(exc)) from exc
    return FileResponse(file, media_type="audio/mp4" if file.suffix == ".m4a" else "audio/wav")


# --------------------------------------------------------------------------
# Another voice for a video that was made
# --------------------------------------------------------------------------


class ChosenVoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=200)
    speed: float = Field(default=1.0, ge=0.8, le=1.3)


class SpeakIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice: ChosenVoice
    #: Every video of the prompt that has a story.
    all: bool = False
    confirm_download: bool = False
    accept_terms: bool = False


@router.post("/{creation_id}/videos/{video_id}/speak")
async def speak(creation_id: str, video_id: str, payload: SpeakIn, request: Request) -> CreationOut:
    """The same story, word for word, in another voice."""

    def change(creation: Creation) -> None:
        video = _video(creation, video_id)
        chosen = [v for v in creation.videos if v.story] if payload.all else [video]
        _check_free(chosen)
        voice = _computer_voice(payload.voice, creation.plan.language)
        need_voices(
            creation,
            chosen,
            voice=voice,
            confirmed=payload.confirm_download,
            accepted=payload.accept_terms,
        )
        remember_voice(voice.id)
        maker.speak(creation, chosen, voice)

    return await _change(creation_id, request, change)


def _check_free(chosen: list[Video]) -> None:
    if any(video.story is None for video in chosen):
        raise api_error(409, "story_missing", "The story is not written yet.")
    if any(maker.is_busy_with(video.id) for video in chosen):
        raise api_error(409, "video_busy", "This video is being made.")


def _computer_voice(given: ChosenVoice, language: Language) -> ComputerVoice:
    found = registry.find(given.id, language)
    if found is None:
        raise api_error(404, "voice_missing", "There is no such voice.")
    return ComputerVoice(id=found[1].id, name=found[1].name[:80], speed=given.speed)


@router.post("/{creation_id}/videos/{video_id}/speak/undo")
async def undo_speak(creation_id: str, video_id: str, request: Request) -> CreationOut:
    def change(creation: Creation) -> None:
        video = _video(creation, video_id)
        _check_free([video])
        before = video.voice_before
        if isinstance(before, ComputerVoice):
            need_voices(creation, [video], voice=before)
        maker.undo_voice(creation, video)

    return await _change(creation_id, request, change)


class ReadingsOut(BaseModel):
    #: Voices that have read the whole story as it is now.
    ready: list[str]


@router.get("/{creation_id}/videos/{video_id}/readings")
async def list_readings(creation_id: str, video_id: str) -> ReadingsOut:
    def look() -> ReadingsOut:
        creation = _get(creation_id)
        video = _video(creation, video_id, idle=False)
        voices = registry.voices(creation.plan.language)
        return ReadingsOut(
            ready=[voice.id for voice in voices if readings.is_ready(creation, video, voice.id)]
        )

    return await asyncio.to_thread(look)


class HearIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice_id: str = Field(max_length=200)


@router.post("/{creation_id}/videos/{video_id}/sample")
async def hear_story(creation_id: str, video_id: str, payload: HearIn) -> FileResponse:
    """The whole story when this voice has read it, and otherwise its first sentence.

    The rest is then read before anything else.
    """

    def make() -> Path:
        creation = _get(creation_id)
        video = _video(creation, video_id, idle=False)
        texts = readings.texts_of(video)
        if not texts:
            raise api_error(409, "story_missing", "The story is not written yet.")
        folder = readings.folder_of(creation, video)
        voice_id = payload.voice_id
        if not speech.is_said(folder, voice_id, texts[:1]):
            engine, voice = _find(voice_id, creation.plan.language)
            if isinstance(engine, LocalVoices) and fetching.terms_missing(engine):
                raise VoiceError("The rules were not accepted.", "voice_terms_required")
            speech.say_scene(engine, voice, texts[0], folder)
        if not speech.is_said(folder, voice_id, texts):
            readings.readings.put_first(video.id, voice_id)
            texts = texts[:1]
        key = hashlib.sha256("\n".join(texts).encode()).hexdigest()[:16]
        file = folder / f"{speech.prefix_of(voice_id)}hear-{key}.m4a"
        if not file.is_file():
            with files.atomic_path(file) as temporary:
                speech.whole_story(voice_id, texts, folder, temporary)
        return file

    return await _sound(make)
