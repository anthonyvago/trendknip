"""Makes the videos of a prompt, in the background.

A creation has two threads: one writes the stories, one makes videos of those that are
written. So a story can be read and changed while the first video is being made. The state is
in the database, so closing the app loses at most the step that was going on.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import threading
from collections.abc import Callable, Coroutine, Sequence
from contextlib import AbstractContextManager
from dataclasses import asdict, dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

from .. import addresses, config, files, models
from ..db import creation_store, reset_connections, store
from ..db.models import new_id
from ..errors import JobCancelled, JobError, is_disk_full
from ..jobs import lanes
from ..jobs.lanes import Need
from ..jobs.queue import queue
from ..pipeline import ffmpeg
from ..providers import LLMProvider, ProviderError, build_provider
from . import ad_scenes, ads, assemble, plots, project, sound, speech, stories
from .model import (
    DRAWN,
    ComputerVoice,
    Creation,
    OwnVoice,
    Picture,
    Scene,
    Story,
    Video,
)
from .pictures.base import Fetch, PictureError, PictureSource, Wish
from .pictures.card import CARD, Card
from .pictures.registry import GONE, sources
from .pictures.stock import other_words
from .pictures.titles import colours_for, name_plate
from .voices import registry as voices
from .voices.base import VoiceError
from .voices.local import LocalVoices
from .voices.recommend import recommended, tone_for

log = logging.getLogger(__name__)

#: How many prompts back a plot does not come again, as long as there are others.
RECENT = 20
POLL_S = 0.3


class Stopped(RuntimeError):
    """The user stopped this video or creation, or the app closes."""


class Maker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._threads: dict[str, list[threading.Thread]] = {}
        self._closing = threading.Event()
        #: Creations and videos that the user stopped while a thread worked on them.
        self._stopped: set[str] = set()
        #: Videos that wait for their turn in a lane.
        self._waiting: set[str] = set()

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        self._closing.clear()
        for creation in creation_store.list_all():
            for video in creation.videos:
                if video.status == "working":
                    creation_store.update_video(video.id, status="waiting")
            if creation.status == "working":
                self.run(creation.id)

    def stop(self) -> None:
        self._closing.set()
        with self._lock:
            threads = [thread for group in self._threads.values() for thread in group]
        for thread in threads:
            thread.join(timeout=5)

    def is_working(self) -> bool:
        with self._lock:
            return any(thread.is_alive() for group in self._threads.values() for thread in group)

    # -- control -----------------------------------------------------------

    def run(self, creation_id: str) -> None:
        """Start or go on with everything of a creation that is not finished."""
        with self._lock:
            self._stopped.discard(creation_id)
            alive = [t for t in self._threads.get(creation_id, []) if t.is_alive()]
            names = {thread.name for thread in alive}
            creation_store.update(creation_id, status="working")
            for name, work in (("stories", self._write_all), ("videos", self._make_all)):
                if f"create-{name}" not in names:
                    thread = threading.Thread(
                        target=self._guarded,
                        args=(work, creation_id),
                        name=f"create-{name}",
                        daemon=True,
                    )
                    alive.append(thread)
                    thread.start()
            self._threads[creation_id] = alive

    def allow(self, video_id: str) -> None:
        self._stopped.discard(video_id)

    def speak(self, creation: Creation, chosen: list[Video], voice: ComputerVoice) -> None:
        """Read the same stories out in another voice. Everything else stays."""
        for video in chosen:
            before = voice_of(creation, video)
            if before == voice:
                continue
            # The one that is there, when several were chosen and none was made yet.
            kept = before if video.status == "done" else video.voice_before
            creation_store.set_voices(video.id, voice, kept)
            self._start_again(video)
        self.run(creation.id)

    def undo_voice(self, creation: Creation, video: Video) -> None:
        """What was said before is still there, so this makes nothing new."""
        if video.voice_before is None:
            return
        creation_store.set_voices(video.id, video.voice_before, voice_of(creation, video))
        self._start_again(video)
        self.run(creation.id)

    def _start_again(self, video: Video) -> None:
        self.allow(video.id)
        creation_store.update_video(video.id, status="waiting", step="", error_code=None)

    def cancel(self, creation: Creation) -> None:
        self._stopped.add(creation.id)
        for video in creation.videos:
            if video.status in ("waiting", "working", "needs_voice"):
                creation_store.update_video(video.id, status="cancelled")
        creation_store.update(creation.id, status="cancelled")

    def cancel_video(self, video: Video) -> None:
        self._stopped.add(video.id)
        if video.status in ("waiting", "working", "needs_voice"):
            creation_store.update_video(video.id, status="cancelled")

    def waits(self, video_id: str) -> bool:
        return video_id in self._waiting

    def is_busy_with(self, video_id: str) -> bool:
        video = creation_store.get_video(video_id)
        return video is not None and video.status == "working"

    def forget(self, creation: Creation) -> None:
        """The user deletes it. Its files go once nothing writes them any more."""
        self.cancel(creation)
        with self._lock:
            threads = self._threads.pop(creation.id, [])
        for thread in threads:
            thread.join(timeout=30)
        creation_store.delete(creation.id)
        files.remove_folder(project.folder_of(creation.id))

    # -- threads -----------------------------------------------------------

    def _guarded(self, work: Callable[[str], None], creation_id: str) -> None:
        lane = f"create {creation_id} {threading.current_thread().name}"
        queue.lanes.join(lane)
        try:
            while True:
                work(creation_id)
                with self._lock:
                    # Something can have been asked for just when this was about to stop.
                    if not self._is_needed(creation_id, stories=work == self._write_all):
                        self._leave(creation_id)
                        return
        except Exception:
            # One video never gets here: that is caught where it is made.
            log.exception("A creation stopped.")
            with self._lock:
                self._leave(creation_id)
        finally:
            queue.lanes.leave(lane)
            reset_connections()

    def _is_needed(self, creation_id: str, *, stories: bool) -> bool:
        if self._is_stopped(creation_id):
            return False
        creation = creation_store.get(creation_id)
        if creation is None or creation.status != "working":
            return False
        waiting = [video for video in creation.videos if video.status == "waiting"]
        return any(video.story is None for video in waiting) if stories else bool(waiting)

    def _leave(self, creation_id: str) -> None:
        threads = self._threads.get(creation_id, [])
        if threading.current_thread() in threads:
            threads.remove(threading.current_thread())

    def _is_stopped(self, creation_id: str, video_id: str = "") -> bool:
        return self._closing.is_set() or creation_id in self._stopped or video_id in self._stopped

    def _write_all(self, creation_id: str) -> None:
        while not self._is_stopped(creation_id):
            creation = creation_store.get(creation_id)
            if creation is None or creation.status in ("cancelled", "done"):
                return
            video = next(
                (v for v in creation.videos if v.status == "waiting" and v.story is None), None
            )
            if video is None:
                return
            self._attempt(creation, video, partial(self._write, creation, video))

    def _make_all(self, creation_id: str) -> None:
        while not self._is_stopped(creation_id):
            creation = creation_store.get(creation_id)
            if creation is None or creation.status == "cancelled":
                return
            waiting = [v for v in creation.videos if v.status == "waiting"]
            ready = next((v for v in waiting if v.story is not None), None)
            if ready is None:
                if not waiting and not any(v.status == "working" for v in creation.videos):
                    self._finish(creation_id)
                    return
                self._closing.wait(POLL_S)
                continue
            self._attempt(creation, ready, partial(self._make, creation, ready))

    def _finish(self, creation_id: str) -> None:
        with self._lock:
            creation = creation_store.get(creation_id)
            # Another video can have been asked for just now.
            if creation and creation.status == "working":
                if any(v.status in ("waiting", "working") for v in creation.videos):
                    return
                creation_store.update(creation_id, status="done")

    def _attempt(self, creation: Creation, video: Video, work: Callable[[], None]) -> None:
        """One step for one video. What goes wrong is for that video alone."""
        code = None
        creation_store.update_video(video.id, status="working", error_code=None)
        try:
            work()
            return
        except (Stopped, JobCancelled, ffmpeg.Cancelled):
            # After closing the app it goes on; the user can also have stopped it.
            stopped = creation.id in self._stopped or video.id in self._stopped
            if creation_store.get_video(video.id):
                creation_store.update_video(video.id, status="cancelled" if stopped else "waiting")
            return
        except Exception as exc:
            code = _code_of(exc)
            log.warning("Video %s failed (%s, %s).", video.id, code, type(exc).__name__)
            if isinstance(exc, ffmpeg.FFmpegError):
                log.warning("It said: %s", exc.stderr.strip()[-600:])
            if code == "internal":
                log.debug("Where it went wrong", exc_info=True)
        creation_store.update_video(video.id, status="failed", error_code=code)

    def _say_step(self, video: Video, of: int, number: int) -> None:
        self._step(video, "voice", number, of)

    def _step(self, video: Video, step: str, done: int = 0, of: int = 0) -> None:
        creation_store.update_video(video.id, step=step, step_done=done, step_of=of)

    def _enter(self, creation: Creation, video: Video, need: Need) -> AbstractContextManager[None]:
        lane = f"create {creation.id} {threading.current_thread().name}"
        return _Turn(self, lane, video.id, need, lambda: self._is_stopped(creation.id, video.id))

    # -- the story ---------------------------------------------------------

    def _write(
        self, creation: Creation, video: Video, stretch: float = 1.0, wish: str = ""
    ) -> None:
        self._step(video, "story")
        earlier = [
            other.story.plot
            for made in reversed(creation_store.list_all(RECENT))
            for other in made.videos
            if other.story and other.story.plot
        ]
        order = stories.order_for(
            creation,
            video.position,
            wish=wish or video.wish,
            stretch=stretch,
            before=video.story,
            used=earlier,
        )
        provider, need = _writer(optional=order.is_told)
        if provider is None or stories.writes_itself(provider, order):
            story = stories.tell(order)
        else:
            with self._enter(creation, video, need):
                story = _until(
                    stories.write(provider, order),
                    lambda: self._is_stopped(creation.id, video.id),
                )
        creation_store.update_video(video.id, story=story, status="waiting", wish="")
        video.story = story

    # -- the video ---------------------------------------------------------

    def _make(self, creation: Creation, video: Video) -> None:
        assert video.story
        folder = project.folder_of(creation.id) / video.id
        folder.mkdir(parents=True, exist_ok=True)
        files.remove_temporary(folder)
        spoken = self._speak(creation, video, folder)
        if spoken is None:
            creation_store.update_video(video.id, status="needs_voice")
            return
        story = video.story
        made = _Made.load(folder, creation, video)
        # With the same pictures and another voice there is nothing to look for or to draw.
        again = [n for n, scene in enumerate(story.scenes) if scene.id not in made.pieces]
        for scene, start, end in zip(story.scenes, spoken.edges, spoken.edges[1:], strict=False):
            scene.start_s, scene.end_s = start / speech.RATE, end / speech.RATE
        if again:
            if not allowed_sources(creation):
                raise PictureError("pictures_missing", "No source has real pictures.", final=True)
            self._find_pictures(creation, video, spoken, folder, again)
        creation_store.update_video(video.id, story=story)

        def stopped() -> bool:
            return self._is_stopped(creation.id, video.id)

        pieces: list[Path] = []
        total = len(story.scenes) + 1
        # Pictures that a scene was cut short by, which the next one begins earlier with.
        early = 0
        with self._enter(creation, video, lanes.PREPARE):
            for number, (scene, frames) in enumerate(zip(story.scenes, spoken.frames, strict=True)):
                self._step(video, "video", number, total)
                assert scene.picture
                how = _How(
                    number,
                    _plate(creation, video, scene, folder),
                    is_real(creation) and scene.picture.source in STOCK,
                )
                if there := made.pieces.get(scene.id):
                    parts, size = assemble.fitted(
                        folder / there.file,
                        there.frames,
                        frames + early,
                        scene.picture,
                        number=number,
                        title=how.title,
                        warm=how.warm,
                        last=number == len(story.scenes) - 1,
                        cancelled=stopped,
                    )
                    early = frames + early - size
                    pieces += parts
                    continue
                piece = assemble.make_piece(
                    scene.picture,
                    frames + early,
                    folder,
                    number=number,
                    title=how.title,
                    warm=how.warm,
                    cancelled=stopped,
                )
                made.pieces[scene.id] = _Piece(piece.name, frames + early, how.key(scene))
                early = 0
                pieces.append(piece)
            made.save(folder, story)
            self._step(video, "video", total - 1, total)
            picture = assemble.join(pieces, folder / "picture.mp4", cancelled=stopped)
            clip_id = project.add(creation.id, video, story, picture, spoken, cancelled=stopped)
        if clip := store.get_clip(clip_id):
            text = project.describe_voice(
                clip.description, voice_of(creation, video), creation.plan.language
            )
            if text != clip.description:
                store.describe_clip(
                    clip_id, title=clip.title, description=text, hashtags=clip.hashtags
                )
        creation_store.update_video(
            video.id,
            status="done",
            step="",
            step_done=0,
            step_of=0,
            clip_id=clip_id,
            outdated=False,
        )
        needed = {piece.file for piece in made.pieces.values()}
        for file in (*folder.glob("piece-*.mp4"), *folder.glob("fit-*.mp4")):
            if file.name not in needed:
                file.unlink(missing_ok=True)

    def _speak(self, creation: Creation, video: Video, folder: Path) -> speech.Spoken | None:
        """The sound of the video, or None when the user still has to record it."""
        assert video.story
        options = creation.options
        soft = sound.under(creation.id, video.position) if options.sound == "soft" else None

        def stopped() -> bool:
            return self._is_stopped(creation.id, video.id)

        voice = voice_of(creation, video)
        if isinstance(voice, OwnVoice):
            recording = folder / "own.wav"
            if not recording.is_file():
                return None
            self._step(video, "voice")
            with self._enter(creation, video, lanes.SPEECH):
                return speech.from_recording(
                    recording, video.story.scenes, folder, under=soft, cancelled=stopped
                )
        story = video.story
        texts = [scene.text for scene in story.scenes]
        if voices.is_gone(voice.id) and not speech.is_said(folder, voice.id, texts):
            # The app no longer has this voice. Two voices in one video would be worse.
            voice = recommended_for(creation, video, speed=voice.speed)
            creation_store.set_voices(video.id, voice, video.voice_before)
        # Another voice reads the same story, word for word. Only a story that nobody has seen
        # as a video yet can be written again, because it is too long or too short.
        keeps_story = (
            story.own
            or video.voice is not None
            or video.clip_id is not None
            or any(scene.picture for scene in story.scenes)
        )
        for attempt in (1, 2):
            scenes = video.story.scenes
            sounds = self._say(creation, video, voice, scenes, folder, stopped)
            seconds = creation.plan.seconds
            pace = voice.speed if video.story.own else speech.pace_for(sounds, seconds)
            if keeps_story or speech.is_near(speech.length_at(sounds, pace), seconds):
                break
            if attempt == 1:
                # The story has too many or too few words for this voice.
                stretch = seconds / speech.natural_length(sounds)
                log.info("A story is written again for its length (%.2f).", stretch)
                self._write(creation, video, stretch=max(0.5, min(2.0, stretch)))
                creation_store.update_video(video.id, status="working")
        spoken = speech.join(sounds, pace, folder, under=soft, cancelled=stopped)
        if all(times is not None for times in spoken.times):
            return speech.with_words(spoken, video.story.scenes, cancelled=stopped)
        with self._enter(creation, video, lanes.SPEECH):
            return speech.with_words(spoken, video.story.scenes, cancelled=stopped)

    def _say(
        self,
        creation: Creation,
        video: Video,
        voice: ComputerVoice,
        scenes: list[Scene],
        folder: Path,
        stopped: Callable[[], bool],
    ) -> list[speech.SceneSound]:
        said = partial(self._say_step, video, len(scenes))
        if speech.is_said(folder, voice.id, [scene.text for scene in scenes]):
            return speech.kept_scenes(voice.id, scenes, folder, cancelled=stopped)
        found = voices.find(voice.id, creation.plan.language)
        if found is None:
            raise VoiceError("There is no such voice on this computer.", "voice_missing")
        engine, speaker = found
        if isinstance(engine, LocalVoices):
            if not engine.is_installed():
                self._download(video, engine, stopped)
            with self._enter(creation, video, lanes.SPEECH):
                return speech.say_scenes(
                    engine, speaker, scenes, folder, on_scene=said, cancelled=stopped
                )
        return speech.say_scenes(engine, speaker, scenes, folder, on_scene=said, cancelled=stopped)

    def _download(self, video: Video, engine: LocalVoices, stopped: Callable[[], bool]) -> None:
        if engine.id not in config.load().create.voice_sets:
            # Deleted since, or never agreed to. The next try asks, see ``api/create.py``.
            raise VoiceError("The voice is not downloaded.", "voice_model_missing")
        shown = -1

        def tell(progress: float) -> None:
            nonlocal shown
            if (percent := int(progress * 100)) != shown:
                shown = percent
                self._step(video, "download", percent, 100)

        tell(0.0)
        models.ensure(engine.model_id, on_progress=tell, cancelled=stopped)

    # -- pictures ----------------------------------------------------------

    def _find_pictures(
        self,
        creation: Creation,
        video: Video,
        spoken: speech.Spoken,
        folder: Path,
        numbers: Sequence[int],
    ) -> None:
        """For the scenes with these numbers. The others have what they need."""
        assert video.story
        scenes = video.story.scenes
        wishes = wishes_for(creation, video)
        used = [
            scene.picture
            for other in creation.videos
            if other.story and other.id != video.id
            for scene in other.story.scenes
            if scene.picture
        ]
        allowed = allowed_sources(creation)
        for number, (scene, wish) in enumerate(zip(scenes, wishes, strict=True)):
            if number not in numbers:
                if scene.picture:
                    used.append(scene.picture)
                continue
            self._step(video, "pictures", number, len(scenes))
            if self._is_stopped(creation.id, video.id):
                raise Stopped
            if scene.picture and scene.picture.file and Path(scene.picture.file).is_file():
                used.append(scene.picture)
                if _is_long_enough(scene.picture, spoken.frames[number] / speech.FPS):
                    continue
                # The same drawing, only longer.
                drawn = Fetch(
                    folder,
                    f"picture-{scene.id}-{new_id()[:4]}",
                    cancelled=lambda: self._is_stopped(creation.id, video.id),
                )
                source = sources()[DRAWN]
                scene.picture = _fetch(source, scene.picture, wish, drawn)
                creation_store.update_video(video.id, story=video.story)
                continue
            to = Fetch(
                folder,
                f"picture-{scene.id}",
                cancelled=lambda: self._is_stopped(creation.id, video.id),
            )
            if scene.picture and scene.picture.source in GONE:
                scene.picture = None  # and its file is gone too
            if scene.picture and scene.picture.chosen:
                scene.picture = self._fetch_chosen(scene.picture, wish, to)
            else:
                scene.picture = self._first_picture(allowed, wish, used, to, wishes)
            used.append(scene.picture)
            creation_store.update_video(video.id, story=video.story)
        pictures = [scene.picture for scene in scenes if scene.picture]
        if all(picture.source == CARD for picture in pictures):
            # Only words is no video. The next time it looks again.
            code = next((p.error_code for p in pictures if p.error_code), "picture_none")
            for scene in scenes:
                scene.picture = None
            creation_store.update_video(video.id, story=video.story)
            raise PictureError(code, "There is no real picture for any scene.")

    def _fetch_chosen(self, picture: Picture, wish: Wish, to: Fetch) -> Picture:
        """Get what the user chose. Without ``ref`` only the source was chosen."""
        source = sources().get(picture.source)
        if source is None or not source.state().ready:
            raise PictureError("picture_missing", "The source of the picture is gone.")
        found = picture if picture.ref else source.find(wish, [])
        if found is None:
            raise PictureError("picture_missing", "The source has nothing that fits.")
        return _fetch(source, found, wish, to).model_copy(update={"chosen": True})

    def choose_picture(
        self,
        creation: Creation,
        video: Video,
        scene: Scene,
        source_id: str | None,
        ref: str | None,
        from_s: float,
    ) -> None:
        """Give one scene another picture. The video itself has to be made again after it."""
        assert video.story
        number = video.story.scenes.index(scene)
        wishes = wishes_for(creation, video)
        wish = wishes[number]
        source = sources()[source_id] if source_id else None
        folder = project.folder_of(creation.id) / video.id
        folder.mkdir(parents=True, exist_ok=True)
        to = Fetch(folder, f"picture-{scene.id}-{new_id()[:4]}")
        used = [s.picture for s in video.story.scenes if s.picture]
        if source and ref:
            given = Picture(source=source.id, ref=ref, kind="video", from_s=from_s, chosen=True)
            scene.picture = _fetch(source, given, wish, to)
        else:
            allowed = [source] if source else allowed_sources(creation)
            picture = self._first_picture(allowed, wish, used, to, wishes)
            scene.picture = picture.model_copy(update={"chosen": source is not None})
        creation_store.update_video(
            video.id, story=video.story, outdated=video.outdated or video.status == "done"
        )

    def thumbnail(self, creation_id: str, video_id: str, picture: Picture) -> Path:
        file = Path(picture.file)
        made_from = f"{file} {file.stat().st_mtime_ns} {picture.from_s}"
        name = hashlib.sha256(made_from.encode()).hexdigest()[:24]
        target = project.folder_of(creation_id) / video_id / f"small-{name}.jpg"
        if not target.is_file():
            start = ["-ss", f"{picture.from_s + 0.5:.2f}"] if picture.kind == "video" else []
            size = "scale=270:480:force_original_aspect_ratio=increase,crop=270:480"
            with files.atomic_path(target) as temporary:
                ffmpeg.run([*start, "-i", str(file), "-frames:v", "1", "-vf", size, str(temporary)])
        return target

    def _first_picture(
        self,
        allowed: list[PictureSource],
        wish: Wish,
        used: list[Picture],
        to: Fetch,
        wishes: list[Wish],
    ) -> Picture:
        if wish.real:
            return self._real_picture(allowed, wish, used, to, wishes)
        failure: PictureError | None = None
        for source in list(allowed):
            try:
                picture = source.find(wish, used)
                if picture is not None:
                    return _fetch(source, picture, wish, to)
            except PictureError as exc:
                log.warning("No picture from %s (%s).", source.id, exc.code)
                failure = exc
                if exc.final:
                    allowed.remove(source)
        raise failure or PictureError("picture_failed", "No source has a picture.")

    def _real_picture(
        self,
        allowed: list[PictureSource],
        wish: Wish,
        used: list[Picture],
        to: Fetch,
        wishes: list[Wish],
    ) -> Picture:
        """What fits best, then the same in other words, then what fits a scene close by, and
        then the words on a card. Never something drawn."""
        if not allowed:
            raise PictureError("pictures_missing", "No source has real pictures.", final=True)
        close = sorted(wishes, key=lambda other: abs(other.scene - wish.scene))
        texts = [wish.text, *other_words(wish.text), *(other.text for other in close)]
        code = "picture_none"
        failure: PictureError | None = None
        broken: list[Picture] = []
        for text in dict.fromkeys(texts):
            for source in list(allowed):
                asked = replace(wish, text=text)
                picture = None
                try:
                    picture = source.find(asked, [*used, *broken])
                    if picture is not None:
                        return _fetch(source, picture, asked, to)
                except PictureError as exc:
                    log.warning("No picture from %s (%s).", source.id, exc.code)
                    failure = exc
                    if picture:
                        broken.append(picture)
                    if exc.final:
                        allowed.remove(source)
        if failure and not allowed:
            raise failure
        card = Card()
        picture = card.find(wish, used)
        assert picture
        made = _fetch(card, picture, wish, to)
        return made.model_copy(update={"error_code": code})


class _Turn:
    """Holds a place in a lane, and says so while it waits for one."""

    def __init__(
        self, maker: Maker, lane: str, video_id: str, need: Need, stopped: Callable[[], bool]
    ) -> None:
        self._waiting, self._video_id = maker._waiting, video_id
        self._entered = queue.lanes.enter(
            lane, need, cancelled=stopped, on_wait=lambda: self._waiting.add(video_id)
        )

    def __enter__(self) -> None:
        try:
            self._entered.__enter__()
        finally:
            self._waiting.discard(self._video_id)

    def __exit__(self, *error: Any) -> bool | None:
        return self._entered.__exit__(*error)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _fetch(source: PictureSource, picture: Picture, wish: Wish, to: Fetch) -> Picture:
    file = source.fetch(picture, wish, to)
    kind = "image" if file.suffix.lower() in _STILLS else "video"
    return picture.model_copy(update={"file": str(file), "kind": kind})


@dataclass(frozen=True)
class _How:
    """What a piece looks like next to its picture."""

    number: int
    title: Path | None
    warm: bool

    def key(self, scene: Scene) -> str:
        picture = scene.picture
        assert picture
        shown = [picture.file, picture.source, picture.ref, picture.from_s, self.number % 4]
        return json.dumps([*shown, self.title.name if self.title else "", self.warm])


@dataclass(frozen=True)
class _Piece:
    file: str
    frames: int
    key: str


@dataclass
class _Made:
    """The pieces that a video was made of, by scene. Another voice uses them again."""

    pieces: dict[str, _Piece]

    _NAME = "pieces.json"

    @classmethod
    def load(cls, folder: Path, creation: Creation, video: Video) -> _Made:
        """Only the pieces that still show what their scene shows now."""
        assert video.story
        try:
            kept = json.loads((folder / cls._NAME).read_text(encoding="utf-8"))
            known = {scene: _Piece(**piece) for scene, piece in kept.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            known = None
        pieces = {}
        for number, scene in enumerate(video.story.scenes):
            if scene.picture is None:
                continue
            warm = is_real(creation) and scene.picture.source in STOCK
            how = _How(number, _plate(creation, video, scene, folder), warm)
            piece = _piece_of_before(scene, how, folder) if known is None else known.get(scene.id)
            if piece and piece.key == how.key(scene) and (folder / piece.file).is_file():
                pieces[scene.id] = piece
        return cls(pieces)

    def save(self, folder: Path, story: Story) -> None:
        scenes = {scene.id for scene in story.scenes}
        self.pieces = {scene: piece for scene, piece in self.pieces.items() if scene in scenes}
        kept = {scene: asdict(piece) for scene, piece in self.pieces.items()}
        files.write_text(folder / self._NAME, json.dumps(kept))


def _piece_of_before(scene: Scene, how: _How, folder: Path) -> _Piece | None:
    """A video of an earlier version has its pieces, and no list of them."""
    if scene.picture is None or scene.start_s is None or scene.end_s is None:
        return None
    frames = round((scene.end_s - scene.start_s) * speech.FPS)
    try:
        file = assemble.piece_file(
            scene.picture, frames, folder, number=how.number, title=how.title, warm=how.warm
        )
    except OSError:
        return None
    return _Piece(file.name, frames, how.key(scene))


def voice_of(creation: Creation, video: Video) -> ComputerVoice | OwnVoice:
    voice = video.voice or creation.options.voice
    if isinstance(voice, ComputerVoice) and not voice.id:
        return recommended_for(creation, video, speed=voice.speed)
    return voice


def recommended_for(creation: Creation, video: Video, *, speed: float = 1.0) -> ComputerVoice:
    """The voice that fits the prompt. Different stories of one prompt get different ones."""
    plan = creation.plan
    tone = tone_for(plan, plots.kind_of(plan, creation.prompt))
    varied = plan.different and plan.count > 1
    voice = recommended(plan.language, tone, video.position, varied=varied)
    return ComputerVoice(id=voice.id, name=voice.name, speed=speed)


#: How much of a scene may go by on the last picture of a drawing.
_STANDS_STILL = 0.2


def _is_long_enough(picture: Picture, seconds: float) -> bool:
    """Only a drawing of the app is made again for a longer sentence. Another video stays on
    its last picture."""
    if picture.source != DRAWN or picture.kind != "video":
        return True
    try:
        length = ffmpeg.probe(Path(picture.file)).duration_s
    except ffmpeg.FFmpegError:
        return True
    return length >= seconds * (1 - _STANDS_STILL)


def wishes_for(creation: Creation, video: Video) -> list[Wish]:
    scenes = video.story.scenes if video.story else []
    seed = int(hashlib.sha256(video.id.encode()).hexdigest()[:8], 16)
    real = is_real(creation)
    return [
        Wish(
            text=scene.wish or (_plain_wish(creation, scenes, number) if real else ""),
            subject=creation.plan.subject,
            # A little more than it needs, so a small change of the voice needs no new one.
            duration_s=((scene.end_s or 0) - (scene.start_s or 0) or 5.0) + 0.5,
            spoken=scene.text,
            shows=scene.shows,
            story=tuple((other.text, other.shows) for other in scenes),
            video=video.position - 1,
            scene=number,
            seed=seed,
            look=creation.options.look,
            cast=tuple(creation.options.characters),
            real=real,
        )
        for number, scene in enumerate(scenes)
    ]


def _plain_wish(creation: Creation, scenes: list[Scene], number: int) -> str:
    """For a text of the user, which nobody described the pictures of."""
    trade = ads.trade_of(" ".join([creation.prompt, *(scene.text for scene in scenes)]))
    if trade is None and creation.plan.language == "en" and other_words(scenes[number].text):
        return scenes[number].text
    return ad_scenes.nth(ads.scenes_of(trade), number)


def _plate(creation: Creation, video: Video, scene: Scene, folder: Path) -> Path | None:
    """The text over a picture, as a picture."""
    lines = [line.strip() for line in scene.title.splitlines() if line.strip()]
    if not lines or (scene.picture and scene.picture.source == CARD):
        return None
    accent = colours_for(wishes_for(creation, video)[0].seed, creation.options.look)[2]
    name = hashlib.sha256(f"{accent}|{lines}".encode()).hexdigest()[:16]
    target = folder / f"title-{name}.png"
    if not target.is_file():
        name_plate(lines[:2], accent, target)
    return target


#: Websites with real videos. Free, so they are used without asking when there is a key.
STOCK = ("pixabay", "pexels")


def is_real(creation: Creation) -> bool:
    return creation.plan.style == "realistic"


def allowed_sources(creation: Creation) -> list[PictureSource]:
    """What may be used now, the most wanted first. Empty when a video with real pictures has
    no source for them: it never becomes a drawn one by itself."""
    every = sources()

    def ready(names: Sequence[str]) -> list[PictureSource]:
        return [every[name] for name in names if name in every and every[name].state().ready]

    chosen = [name for name in creation.options.pictures if name != DRAWN]
    if is_real(creation):
        return ready(chosen) or ready(STOCK)
    if creation.plan.style == "drawn":
        chosen = [name for name in chosen if name not in STOCK]
    return ready([*chosen, DRAWN])


_STILLS = {".jpg", ".jpeg", ".png", ".webp"}


def _writer(*, optional: bool) -> tuple[LLMProvider | None, Need]:
    """The AI that writes. None when there is none and the app can tell the story itself."""
    settings = config.load()
    if settings.active_provider == "quick":
        if optional:
            return None, lanes.MODEL_HERE
        raise stories.Refused("writer_missing", "there is no AI to write this")
    provider = build_provider(settings.active_provider, settings)
    try:
        provider.check_ready()
    except ProviderError:
        if optional:
            return None, lanes.MODEL_HERE
        raise
    if addresses.is_this_computer(provider.address):
        return provider, lanes.MODEL_HERE
    return provider, lanes.ask_server(addresses.origin(provider.address), jobs=1)


def _until[T](work: Coroutine[Any, Any, T], stopped: Callable[[], bool]) -> T:
    """Wait for an answer, but not when the user stops."""

    async def wait() -> T:
        task = asyncio.ensure_future(work)
        while True:
            done, _ = await asyncio.wait({task}, timeout=POLL_S)
            if done:
                return task.result()
            if stopped():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                raise Stopped

    return asyncio.run(wait())


def _code_of(exc: Exception) -> str:
    if isinstance(exc, stories.Refused | PictureError | JobError | VoiceError):
        return exc.code
    if isinstance(exc, ffmpeg.FFmpegError):
        return "disk_full" if exc.disk_full else "create_failed"
    if isinstance(exc, OSError | sqlite3.Error) and is_disk_full(exc):
        return "disk_full"
    return "internal"


#: Process-wide.
maker = Maker()
