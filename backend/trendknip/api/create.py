"""Videos from a prompt (docs/API.md)."""

from __future__ import annotations

import asyncio
import shutil
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import config, disk, files, paths, recordings
from ..create import facts, plots, project, readings, speech, stories
from ..create.maker import allowed_sources, maker, recommended_for, voice_of
from ..create.model import (
    DRAWN,
    MAX_PROMPT,
    MAX_SCENES,
    MAX_VIDEOS,
    ComputerVoice,
    Creation,
    Options,
    OwnVoice,
    Plan,
    Scene,
    Story,
    Video,
)
from ..create.pictures.registry import sources
from ..create.shows import Shows
from ..create.understand import language_of, understand
from ..create.unsuitable import is_unsuitable
from ..create.voices import fetching
from ..create.voices import registry as voices
from ..create.voices.local import set_of
from ..create.voices.recommend import recommended, tone_for
from ..db import creation_store, store
from ..db.models import new_id
from ..importers.files import ACCEPTED_FORMATS
from ..pipeline import ffmpeg
from ..providers import ProviderError, build_provider, needs_notice
from ..security import Security
from .errors import api_error
from .schemas import PathIn
from .uploads import receive_file

router = APIRouter(tags=["create"])

#: Newest creations in the list. The menu asks for it all the time.
LISTED = 20
#: Room for one video with everything it is made of.
BYTES_PER_VIDEO = 150_000_000


class PictureOut(BaseModel):
    source: str
    ref: str
    kind: str
    from_s: float
    credit: str
    synthetic: bool
    chosen: bool
    error_code: str
    thumbnail_url: str | None


class SceneOut(BaseModel):
    id: str
    text: str
    wish: str
    title: str
    shows: Shows | None
    picture: PictureOut | None
    start_s: float | None
    end_s: float | None


class StoryOut(BaseModel):
    title: str
    description: str
    hashtags: list[str]
    hero: str
    place: str
    ending: str
    to_check: bool
    scenes: list[SceneOut]


class PreviewOut(BaseModel):
    url: str
    start_s: float
    end_s: float


class VideoOut(BaseModel):
    id: str
    position: int
    status: str
    step: str
    step_done: int
    step_of: int
    waits: bool
    error_code: str | None
    preview: PreviewOut | None
    disclose: bool
    outdated: bool
    story: StoryOut | None
    clip_id: str | None
    #: None for a recording of the user.
    voice: SpokenByOut | None
    #: Fits the prompt, whatever the user chose.
    recommended_voice: str
    can_undo_voice: bool


class SpokenByOut(BaseModel):
    id: str
    name: str
    source: str


class CreationOut(BaseModel):
    id: str
    prompt: str
    plan: Plan
    options: Options
    status: str
    job_id: str | None
    created_at: str
    videos: list[VideoOut]


def _out(creation: Creation, request: Request) -> CreationOut:
    security: Security = request.app.state.security
    return CreationOut(
        id=creation.id,
        prompt=creation.prompt,
        plan=creation.plan,
        options=creation.options,
        status=creation.status,
        job_id=creation.job_id,
        created_at=creation.created_at,
        videos=[_video_out(creation, video, security) for video in creation.videos],
    )


def _video_out(creation: Creation, video: Video, security: Security) -> VideoOut:
    scenes = video.story.scenes if video.story else []
    clip = store.get_clip(video.clip_id) if video.clip_id else None
    preview = None
    if clip and clip.found_start_s is not None and clip.found_end_s is not None:
        url = security.sign(f"/media/source/{clip.job_id}")
        preview = PreviewOut(url=url, start_s=clip.found_start_s, end_s=clip.found_end_s)
    story = None
    if video.story:
        given = video.story.model_dump(exclude={"scenes", "own", "plot"})
        story = StoryOut(**given, scenes=[_scene_out(creation, video, s, security) for s in scenes])
    return VideoOut(
        **video.model_dump(exclude={"creation_id", "story", "wish", "voice", "voice_before"}),
        voice=_spoken_by(creation, video),
        recommended_voice=recommended_for(creation, video).id,
        can_undo_voice=video.voice_before is not None,
        waits=maker.waits(video.id),
        preview=preview,
        disclose=any(scene.picture and scene.picture.synthetic for scene in scenes),
        story=story,
    )


def _spoken_by(creation: Creation, video: Video) -> SpokenByOut | None:
    voice = voice_of(creation, video)
    if isinstance(voice, OwnVoice):
        return None
    return SpokenByOut(id=voice.id, name=voice.name, source=voice.id.partition(":")[0] or "system")


def _scene_out(creation: Creation, video: Video, scene: Scene, security: Security) -> SceneOut:
    picture = None
    if scene.picture:
        there = bool(scene.picture.file) and Path(scene.picture.file).is_file()
        path = f"/media/create/{creation.id}/{video.id}/{scene.id}"
        picture = PictureOut(
            **scene.picture.model_dump(exclude={"file"}),
            thumbnail_url=security.sign(path) if there else None,
        )
    return SceneOut(**scene.model_dump(exclude={"picture"}), picture=picture)


# --------------------------------------------------------------------------
# What can be used
# --------------------------------------------------------------------------


class WriterOut(BaseModel):
    provider: str
    model: str
    server: str | None
    ready: bool
    error_code: str | None
    notice: bool


class PictureSourceOut(BaseModel):
    id: str
    ready: bool
    error_code: str | None
    needs_key: bool
    online: bool


class ChoicesOut(BaseModel):
    writer: WriterOut
    pictures: list[PictureSourceOut]


@router.get("/api/create/choices")
async def choices() -> ChoicesOut:
    def look() -> ChoicesOut:
        return ChoicesOut(
            writer=_writer(config.load()),
            pictures=[
                PictureSourceOut(id=source.id, **vars(source.state()))
                for source in sources().values()
            ],
        )

    return await asyncio.to_thread(look)


def _writer(settings: config.Settings) -> WriterOut:
    name = settings.active_provider
    code = None
    if name == "quick":
        return WriterOut(
            provider=name,
            model="",
            server=None,
            ready=False,
            error_code="writer_missing",
            notice=False,
        )
    provider = build_provider(name, settings)
    try:
        provider.check_ready()
    except ProviderError as exc:
        code = exc.code
    return WriterOut(
        provider=name,
        model=provider.model,
        server=settings.receiver(name),
        ready=code is None,
        error_code=code,
        notice=needs_notice(settings),
    )


# --------------------------------------------------------------------------
# Creations
# --------------------------------------------------------------------------


class PromptIn(BaseModel):
    prompt: str = Field(max_length=MAX_PROMPT)


class CreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(default="", max_length=MAX_PROMPT)
    #: A part of a plan. The rest is read from the prompt.
    plan: dict[str, Any] | None = None
    options: Options | None = None
    stories: list[str] | None = Field(default=None, max_length=MAX_VIDEOS)
    confirm_download: bool = False
    accept_terms: bool = False


class RecommendedOut(BaseModel):
    id: str
    name: str
    varied: bool


class UnderstoodOut(Plan):
    #: How many different stories the app has for this without an AI.
    stories: int
    #: When the app tells them: how long the video can be at most, about. None when an AI writes.
    longest_s: int | None
    #: What an ad or invitation still needs: "name", "what", or "when".
    missing: list[str]
    #: The voice that fits, and whether the other videos get other ones.
    voice: RecommendedOut


@router.post("/api/create/understand")
async def understand_prompt(payload: PromptIn) -> UnderstoodOut:
    def run() -> UnderstoodOut:
        plan = understand(payload.prompt)
        voice = recommended(plan.language, tone_for(plan, plots.kind_of(plan, payload.prompt)))
        told = plots.tellable(plan, payload.prompt)
        longest = None
        if plan.kind == "story" and _can_tell(config.load(), plan, payload.prompt, plan.count):
            words = plots.most_words(told, plan.count)
            longest = round(words / stories.WORDS_PER_S / speech.SLOWEST)
        return UnderstoodOut(
            **plan.model_dump(),
            stories=stories.count_told(plan, payload.prompt),
            longest_s=longest,
            voice=RecommendedOut(
                id=voice.id, name=voice.name, varied=plan.different and plan.count > 1
            ),
            missing=[*facts.missing(plan.kind, plan.facts)] if plan.facts else [],
        )

    return await asyncio.to_thread(run)


@router.post("/api/create", status_code=201)
async def start(payload: CreateIn, request: Request) -> CreationOut:
    return _out(await asyncio.to_thread(_start, payload), request)


def _start(payload: CreateIn) -> Creation:
    given = [text for text in payload.stories or [] if text.strip()]
    prompt = payload.prompt.strip()
    if not prompt and not given:
        raise api_error(422, "prompt_empty", "Say what the videos are about.")
    if is_unsuitable(" ".join([prompt, *given])):
        raise api_error(422, "prompt_unsuitable", "The app does not make this.")
    settings = config.load()
    plan = _plan(prompt or given[0], payload.plan)
    if not prompt and "style" not in (payload.plan or {}):
        plan.style = ""  # the screen could not show what these stories ask for
    if not given and plan.story:
        given = [plan.story]
    if given:
        plan.count = len(given)
        if "language" not in plan.said and plan.language == understand(prompt).language:
            # Nobody chose one, and the stories can be in another language than the prompt.
            plan.language = language_of(" ".join(given)) or plan.language
    elif plan.facts and (needed := facts.missing(plan.kind, plan.facts)):
        raise api_error(422, f"ad_needs_{needed[0]}", "The prompt does not say enough.")
    elif not _can_tell(settings, plan, prompt, plan.count):
        _check_writer(settings)
    options = payload.options or _defaults(settings, plan)
    if isinstance(options.voice, ComputerVoice):
        if voices.is_gone(options.voice.id):
            options.voice = ComputerVoice(speed=options.voice.speed)
        if options.voice.id and voices.find(options.voice.id, plan.language) is None:
            raise api_error(404, "voice_missing", "There is no such voice.")
    if space := disk.missing(paths.ensure_layout(), plan.count * BYTES_PER_VIDEO):
        raise api_error(507, "disk_full", "There is not enough free disk space.", **vars(space))

    creation = Creation(prompt=prompt, plan=plan, options=options)
    if not allowed_sources(creation):
        raise api_error(409, "pictures_missing", "No source has real pictures.")
    creation.videos = [
        Video(
            creation_id=creation.id,
            position=number + 1,
            story=_given_story(given[number]) if given else None,
        )
        for number in range(plan.count)
    ]
    need_voices(
        creation,
        creation.videos,
        confirmed=payload.confirm_download,
        accepted=payload.accept_terms,
    )
    if isinstance(options.voice, ComputerVoice) and options.voice.id:
        remember_voice(options.voice.id)
    creation_store.add(creation)
    maker.run(creation.id)
    return creation


def need_voices(
    creation: Creation,
    videos: Sequence[Video],
    *,
    voice: ComputerVoice | None = None,
    confirmed: bool = False,
    accepted: bool = False,
    new_story: bool = False,
) -> None:
    """The user agrees to the rules of a set before its first use, and a set that they deleted
    or that the app may not get by itself only comes after a yes. Otherwise the video waits.

    ``voice``: instead of the one that the videos have. What a voice said before needs no set,
    unless there comes a ``new_story``.
    """
    needed = []
    for video in videos:
        wanted = voice or voice_of(creation, video)
        one = set_of(wanted.id) if isinstance(wanted, ComputerVoice) else None
        if one is None or one in needed:
            continue
        assert isinstance(wanted, ComputerVoice)
        if new_story or not readings.is_ready(creation, video, wanted.id):
            needed.append(one)
    rules = [one.id for one in needed if fetching.terms_missing(one)]
    missing = [one.id for one in needed if not one.is_installed()]
    asked = [one for one in missing if not fetching.may_fetch(one)]
    if rules and not accepted:
        message = "The user has to see the rules of this voice first."
        raise api_error(409, "voice_terms_required", message, sets=rules)
    if asked and not confirmed:
        message = "This voice has to be downloaded first."
        raise api_error(409, "voice_download_required", message, sets=asked)
    if rules:
        fetching.accept_terms(rules)
    if asked:
        fetching.ask_for(asked)


def _plan(prompt: str, given: dict[str, Any] | None) -> Plan:
    plan = understand(prompt)
    if not given:
        return plan
    try:
        return Plan.model_validate({**plan.model_dump(), **given})
    except ValueError as exc:
        raise api_error(422, "invalid_request", "The plan does not fit.") from exc


def _given_story(text: str) -> Story:
    try:
        return stories.from_text(text)
    except stories.Refused as exc:
        raise api_error(422, exc.code, str(exc)) from exc


def _can_tell(settings: config.Settings, plan: Plan, prompt: str, count: int) -> bool:
    """Whether the app needs no AI for this many stories. A larger or cloud model that is
    ready is asked anyway, so then the user has to have seen the notice."""
    if stories.count_told(plan, prompt) < count:
        return False
    writer = _writer(settings)
    return bool(writer.error_code) or stories.is_small(writer.provider, writer.model)


def _check_more(creation: Creation, *, wish: str = "") -> None:
    settings = config.load()
    count = len(creation.videos) + 1
    if wish or not _can_tell(settings, creation.plan, creation.prompt, count):
        _check_writer(settings)


def _check_writer(settings: config.Settings) -> None:
    writer = _writer(settings)
    if writer.error_code:
        raise api_error(409, writer.error_code, "No AI can write.", provider=writer.provider)
    if writer.notice:
        raise api_error(
            409,
            "ai_notice_required",
            "The user has not been told that text goes to this server.",
            provider=writer.provider,
            server=writer.server,
        )


def _defaults(settings: config.Settings, plan: Plan) -> Options:
    chosen = settings.create
    voice = getattr(chosen.voices, plan.language) or ""
    if voice and voices.find(voice, plan.language) is None:
        voice = ""  # one of the system that the user removed
    return Options(
        voice=OwnVoice(kind="own")
        if chosen.own_voice
        else ComputerVoice(id=voice, speed=chosen.speed),
        pictures=chosen.pictures or [DRAWN],
        sound=chosen.sound,
    )


@router.get("/api/create")
async def list_creations(request: Request, job_id: str | None = None) -> list[CreationOut]:
    """The newest ones, or the one that made a project."""

    def find() -> list[Creation]:
        if job_id is None:
            return creation_store.list_all(LISTED)
        one = creation_store.of_job(job_id)
        return [one] if one else []

    found = await asyncio.to_thread(find)
    return await asyncio.to_thread(lambda: [_out(creation, request) for creation in found])


def _get(creation_id: str) -> Creation:
    creation = creation_store.get(creation_id)
    if creation is None:
        raise api_error(404, "not_found", "There is no such creation.")
    return creation


async def _change(
    creation_id: str, request: Request, work: Callable[[Creation], None] = lambda _: None
) -> CreationOut:
    """Do something with a creation and answer how it is then."""

    def run() -> CreationOut:
        work(_get(creation_id))
        return _out(_get(creation_id), request)

    return await asyncio.to_thread(run)


@router.get("/api/create/{creation_id}")
async def get_creation(creation_id: str, request: Request) -> CreationOut:
    return await _change(creation_id, request)


@router.post("/api/create/{creation_id}/cancel")
async def cancel(creation_id: str, request: Request) -> CreationOut:
    return await _change(creation_id, request, maker.cancel)


@router.post("/api/create/{creation_id}/resume")
async def resume(creation_id: str, request: Request) -> CreationOut:
    def go_on(creation: Creation) -> None:
        again = [v for v in creation.videos if v.status in ("cancelled", "failed")]
        need_voices(creation, again)
        for video in again:
            _again(video)
        maker.run(creation.id)

    return await _change(creation_id, request, go_on)


def remember_voice(voice_id: str) -> None:
    """What the user chose goes first in the list from now on."""

    def add(settings: config.Settings) -> config.Settings:
        known = settings.create.favourite_voices
        settings.create.favourite_voices = [voice_id, *(v for v in known if v != voice_id)][:100]
        return settings

    if voice_id not in config.load().create.favourite_voices:
        config.update(add)


def _again(video: Video) -> None:
    maker.allow(video.id)
    creation_store.update_video(video.id, status="waiting", step="", error_code=None)


@router.delete("/api/create/{creation_id}", status_code=204)
async def delete(creation_id: str) -> None:
    await asyncio.to_thread(lambda: maker.forget(_get(creation_id)))


@router.post("/api/create/{creation_id}/videos")
async def add_video(creation_id: str, request: Request) -> CreationOut:
    def add(creation: Creation) -> None:
        if len(creation.videos) >= MAX_VIDEOS:
            raise api_error(409, "too_many_videos", "A creation has at most ten videos.")
        _check_more(creation)
        last = max((video.position for video in creation.videos), default=0)
        video = Video(creation_id=creation.id, position=last + 1)
        need_voices(creation, [video])
        creation_store.add_video(video)
        maker.run(creation.id)

    return await _change(creation_id, request, add)


# --------------------------------------------------------------------------
# One video
# --------------------------------------------------------------------------


def _video(creation: Creation, video_id: str, *, idle: bool = True) -> Video:
    video = next((video for video in creation.videos if video.id == video_id), None)
    if video is None:
        raise api_error(404, "not_found", "There is no such video.")
    if idle and video.status == "working":
        raise api_error(409, "busy", "This video is being made.")
    return video


@router.post("/api/create/{creation_id}/videos/{video_id}/cancel")
async def cancel_video(creation_id: str, video_id: str, request: Request) -> CreationOut:
    def stop(creation: Creation) -> None:
        maker.cancel_video(_video(creation, video_id, idle=False))

    return await _change(creation_id, request, stop)


@router.post("/api/create/{creation_id}/videos/{video_id}/make")
async def make_video(creation_id: str, video_id: str, request: Request) -> CreationOut:
    def make(creation: Creation) -> None:
        video = _video(creation, video_id)
        if video.story is None:
            _check_more(creation)
        need_voices(creation, [video])
        _again(video)
        maker.run(creation.id)

    return await _change(creation_id, request, make)


class RewriteIn(BaseModel):
    wish: str = Field(default="", max_length=500)


@router.post("/api/create/{creation_id}/videos/{video_id}/rewrite")
async def rewrite(
    creation_id: str, video_id: str, payload: RewriteIn, request: Request
) -> CreationOut:
    def write(creation: Creation) -> None:
        video = _video(creation, video_id)
        if is_unsuitable(payload.wish):
            raise api_error(422, "prompt_unsuitable", "The app does not make this.")
        _check_more(creation, wish=payload.wish.strip())
        need_voices(creation, [video], new_story=True)
        creation_store.forget_story(video.id, payload.wish.strip())
        _again(video)
        maker.run(creation.id)

    return await _change(creation_id, request, write)


class SceneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(default=None, max_length=40)
    text: str = Field(min_length=1, max_length=300)
    wish: str = Field(default="", max_length=300)
    #: None keeps what it was.
    title: str | None = Field(default=None, max_length=120)
    shows: Shows | None = None


class VideoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    hashtags: list[str] | None = Field(default=None, max_length=10)
    scenes: list[SceneIn] | None = Field(default=None, min_length=1, max_length=MAX_SCENES)


@router.patch("/api/create/{creation_id}/videos/{video_id}")
async def change_video(
    creation_id: str, video_id: str, payload: VideoIn, request: Request
) -> CreationOut:
    return await _change(
        creation_id, request, lambda c: _change_video(c, _video(c, video_id), payload)
    )


def _change_video(creation: Creation, video: Video, payload: VideoIn) -> None:
    if video.story is None:
        raise api_error(409, "story_missing", "The story is not written yet.")
    before = video.story
    story = before.model_copy(deep=True)
    if payload.title is not None and (title := " ".join(payload.title.split())):
        story.title = title
    if payload.description is not None:
        story.description = payload.description.strip()
    if payload.hashtags is not None:
        story.hashtags = [tag for tag in stories.clean_hashtags(payload.hashtags) if tag]
    outdated = video.outdated
    if payload.scenes is not None:
        known = {scene.id: scene for scene in before.scenes}
        story.scenes = [_scene(given, known) for given in payload.scenes]
        if [_visible(scene) for scene in story.scenes] != [_visible(s) for s in before.scenes]:
            story.own = True
            outdated = outdated or video.status == "done"
    if is_unsuitable(
        " ".join([story.title, story.description, story.text, *(s.title for s in story.scenes)])
    ):
        raise api_error(422, "prompt_unsuitable", "The app does not make this.")
    creation_store.update_video(video.id, story=story, outdated=outdated)
    clip = store.get_clip(video.clip_id) if video.clip_id else None
    if clip and clip.title == before.title:  # the user did not give the clip another one
        store.describe_clip(
            clip.id,
            title=story.title,
            description=project.describe_voice(
                story.description, voice_of(creation, video), creation.plan.language
            ),
            hashtags=story.hashtags,
        )


def _visible(scene: Scene) -> tuple[object, ...]:
    return scene.text, scene.wish, scene.shows, scene.title


def _scene(given: SceneIn, known: dict[str, Scene]) -> Scene:
    earlier = known.pop(given.id, None) if given.id else None
    text, wish, seen = stories.spoken(given.text), given.wish.strip(), given.shows
    title = None if given.title is None else given.title.strip()
    if not text:
        raise api_error(422, "story_unusable", "A scene has no text that can be said.")
    if earlier is None:
        return Scene(id=new_id(), text=text, wish=wish, shows=seen, title=title or "")
    if wish == earlier.wish:
        if text != earlier.text and seen in (None, earlier.shows):
            wish, seen = "", None  # what was drawn belonged to the earlier text
        else:
            seen = seen or earlier.shows
    scene = earlier.model_copy(update={"text": text, "wish": wish, "shows": seen})
    is_other = _visible(scene) != _visible(earlier)
    if title is not None:
        scene.title = title
    chosen = earlier.picture is not None and earlier.picture.chosen
    if not chosen and is_other:
        scene.picture = None
    return scene


@router.post("/api/create/{creation_id}/videos/{video_id}/voice")
async def own_voice_file(
    creation_id: str, video_id: str, payload: PathIn, request: Request
) -> CreationOut:
    file = Path(payload.path)
    if not file.is_absolute() or not await asyncio.to_thread(file.is_file):
        raise api_error(404, "file_missing", "The file does not exist.")
    return await _change(creation_id, request, lambda c: _use_voice(c, video_id, file))


@router.post("/api/create/{creation_id}/videos/{video_id}/voice/upload")
async def own_voice_upload(creation_id: str, video_id: str, request: Request) -> CreationOut:
    size = request.headers.get("content-length", "")
    if not size.isdigit() or int(size) > recordings.MAX_BYTES:
        raise api_error(422, "voice_too_long", "The recording is too large.")
    folder = Path(await asyncio.to_thread(tempfile.mkdtemp, dir=paths.creations_dir()))
    try:
        await receive_file(request, folder / "upload")
        return await _change(
            creation_id, request, lambda c: _use_voice(c, video_id, folder / "upload")
        )
    finally:
        await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)


def _use_voice(creation: Creation, video_id: str, file: Path) -> None:
    """The user read the story of one video. That video then has their voice."""
    video = _video(creation, video_id)
    if video.story is None:
        raise api_error(409, "story_missing", "The story is not written yet.")
    folder = project.folder_of(creation.id) / video.id
    folder.mkdir(parents=True, exist_ok=True)
    try:
        info = ffmpeg.probe(file, formats=ACCEPTED_FORMATS)
        if not info.has_audio:
            raise api_error(422, "no_audio", "The file has no sound.")
        with files.atomic_path(folder / "own.wav") as temporary:
            recordings.make_sound(file, temporary)
    except recordings.BadRecording as exc:
        raise api_error(422, exc.code, str(exc)) from exc
    except ffmpeg.FFmpegError as exc:
        raise api_error(422, "unreadable_media", "The sound cannot be read.") from exc
    before = voice_of(creation, video) if video.clip_id else None
    is_own = isinstance(before, OwnVoice)
    creation_store.set_voices(
        video.id, OwnVoice(kind="own"), video.voice_before if is_own else before
    )
    _again(video)
    maker.run(creation.id)


class ChoosePictureIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str | None = Field(default=None, max_length=40)
    ref: str | None = Field(default=None, max_length=500)
    from_s: float = Field(default=0, ge=0)


@router.post("/api/create/{creation_id}/videos/{video_id}/scenes/{scene_id}/picture")
async def choose_picture(
    creation_id: str, video_id: str, scene_id: str, payload: ChoosePictureIn, request: Request
) -> CreationOut:
    return await _change(
        creation_id, request, lambda c: _choose_picture(c, video_id, scene_id, payload)
    )


def _choose_picture(
    creation: Creation, video_id: str, scene_id: str, payload: ChoosePictureIn
) -> None:
    video = _video(creation, video_id)
    scene = next((s for s in video.story.scenes if s.id == scene_id), None) if video.story else None
    if video.story is None or scene is None:
        raise api_error(404, "not_found", "There is no such scene.")
    if payload.source is not None:
        source = sources().get(payload.source)
        if source is None or not source.state().ready:
            raise api_error(409, "picture_source_missing", "This source cannot be used now.")
    maker.choose_picture(creation, video, scene, payload.source, payload.ref, payload.from_s)


@router.get("/media/create/{creation_id}/{video_id}/{scene_id}")
async def scene_picture(creation_id: str, video_id: str, scene_id: str) -> FileResponse:
    """A small still of the picture of a scene."""

    def make() -> Path | None:
        video = creation_store.get_video(video_id)
        if video is None or video.creation_id != creation_id or video.story is None:
            return None
        scene = next((s for s in video.story.scenes if s.id == scene_id), None)
        if scene is None or scene.picture is None or not Path(scene.picture.file).is_file():
            return None
        return maker.thumbnail(creation_id, video_id, scene.picture)

    file = await asyncio.to_thread(make)
    if file is None:
        raise api_error(404, "media_missing", "The picture is gone.")
    return FileResponse(file, media_type="image/jpeg")
