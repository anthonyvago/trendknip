"""Makes a normal project of the finished videos (SPECIFICATION.md, 8.8).

The file of the project only grows: every video is added at the end, also when it is made
again. So the times and words of the other clips never move, and neither does what the user
changed in them. Every version of the file has its own name, because an export or the player
can still be reading the one before.
"""

from __future__ import annotations

import logging
import threading
import wave
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from .. import files, paths
from ..config import load as load_settings
from ..db import creation_store, rights_store, store
from ..db.models import Clip, ClipEdit, Framing, Job, Source, TitleCard, new_id, utcnow
from ..db.models import Transcript as TranscriptRow
from ..db.rights_store import Rights
from ..jobs.exports import exports
from ..pipeline import editing, ffmpeg, prepare
from ..pipeline.transcript import Segment, Transcript, Word
from . import assemble
from .model import AnyVoice, ComputerVoice, Creation, Language, Story, Video
from .speech import FPS, RATE, Spoken
from .voices.local import set_of

log = logging.getLogger(__name__)

#: In ``Job.provider`` and ``Clip.provider``.
PROVIDER = "made"

#: One video at a time is added, whatever its creation.
_adding = threading.Lock()

_CAPTIONS = {"top": 0.72, "middle": 0.42, "bottom": None}


def folder_of(creation_id: str) -> Path:
    return paths.creations_dir() / creation_id


def add(
    creation_id: str,
    video: Video,
    story: Story,
    picture: Path,
    spoken: Spoken,
    *,
    cancelled: Callable[[], bool] = lambda: False,
) -> str:
    """Put a finished video in the project, and return the id of its clip."""
    with _adding:
        creation = creation_store.get(creation_id)
        if creation is None:
            raise ffmpeg.Cancelled("The creation is gone.")
        job = store.get_job(creation.job_id) if creation.job_id else None
        source = store.get_source(job.source_id) if job else None
        parts = folder_of(creation.id) / "parts"
        if job is None or source is None:
            # The first video, or the user deleted the project meanwhile.
            files.remove_folder(parts)
            job = source = None
        parts.mkdir(parents=True, exist_ok=True)
        number = len(list(parts.glob("*.mp4")))
        start_s = sum(_length(file) for file in sorted(parts.glob("*.wav")))
        files.replace(spoken.sound, parts / f"{number:04}.wav")
        files.replace(picture, parts / f"{number:04}.mp4")
        try:
            return _publish(creation, video, story, spoken, job, source, start_s, cancelled)
        except BaseException:
            # Otherwise the next video would stand behind one that nobody knows.
            (parts / f"{number:04}.wav").unlink(missing_ok=True)
            (parts / f"{number:04}.mp4").unlink(missing_ok=True)
            raise


def _publish(
    creation: Creation,
    video: Video,
    story: Story,
    spoken: Spoken,
    job: Job | None,
    source: Source | None,
    start_s: float,
    cancelled: Callable[[], bool],
) -> str:
    parts = folder_of(creation.id) / "parts"
    sounds = sorted(parts.glob("*.wav"))
    is_new = job is None or source is None
    source = source or Source(
        id=new_id(), type="upload", path="", title=creation.plan.subject[:200], filename=None
    )
    job = job or Job(id=new_id(), source_id=source.id, status="done", provider=PROVIDER)
    media = paths.source_media_dir(source.id)
    media.mkdir(parents=True, exist_ok=True)
    work = paths.job_work_dir(job.id)
    work.mkdir(parents=True, exist_ok=True)

    whole = parts / "whole.wav.tmp"
    try:
        _join_sounds(sounds, whole)
        file = media / f"source-{len(sounds)}-{new_id()[:4]}.mp4"
        assemble.join(sorted(parts.glob("*.mp4")), file, sound=whole, cancelled=cancelled)
        # The pauses of the editor are measured in this.
        prepare.extract_audio(whole, work / "audio.wav", cancelled=cancelled)
    finally:
        whole.unlink(missing_ok=True)

    transcript = _transcript(job.id, creation.plan.language)
    first = len(transcript.words)
    _append(transcript, spoken, start_s)
    end_s = start_s + spoken.duration_s

    source.path, source.duration_s = str(file), end_s
    source.width, source.height, source.fps = assemble.WIDTH, assemble.HEIGHT, float(FPS)
    source.size_bytes, source.file_state = file.stat().st_size, "present"
    source.file_changed_at = utcnow()

    clip = Clip(
        id=video.clip_id or new_id(),
        job_id=job.id,
        start_s=start_s,
        end_s=end_s,
        rank=video.position,
        start_word=first,
        end_word=len(transcript.words) - 1,
        title=story.title,
        status="kept",
        provider=PROVIDER,
        titles=[story.title],
        description=story.description,
        hashtags=story.hashtags,
        payoff_word=len(transcript.words) - 1,
    )
    with editing.lock:
        if is_new:
            store.create_source(source)
            rights_store.save(source.id, Rights("made"))
            job.progress, job.finished_at = 1.0, utcnow()
            store.create_job(job)
            creation_store.update(creation.id, job_id=job.id)
        transcript.save(editing.transcript_file(job.id))
        store.upsert_transcript(
            TranscriptRow(
                job_id=job.id,
                json_path=str(editing.transcript_file(job.id)),
                language=transcript.language,
                word_count=len(transcript.words),
                source="made",
            )
        )
        if not is_new:
            store.update_source(source, store.FILE_COLUMNS)
        earlier = store.get_clip(clip.id)
        known = earlier is not None
        edit = store.get_clip_edit(clip.id)
        store.put_clip(clip)
        if earlier and edit and _says_the_same(transcript, earlier, clip):
            _keep_edits(transcript, earlier, edit, clip)
        if earlier and edit:
            _keep_comments(earlier, clip)
        if not known:
            store.upsert_clip_edit(_first_look(creation, clip.id))
    _remove_older(source, file)
    return clip.id


#: The rules of one set ask that viewers can read who speaks.
_MADE_BY_AI = {
    "en": "The voice in this video was made by a computer (AI).",
    "nl": "De stem in deze video is gemaakt door een computer (AI).",
}


def describe_voice(description: str, voice: AnyVoice, language: Language) -> str:
    """The description for viewers, with a line about the voice when its rules ask for one."""
    for line in _MADE_BY_AI.values():
        description = description.replace(line, "").strip()
    one = set_of(voice.id) if isinstance(voice, ComputerVoice) else None
    if one and one.needs_terms:
        return f"{description}\n\n{_MADE_BY_AI[language]}".strip()
    return description


def _says_the_same(transcript: Transcript, earlier: Clip, clip: Clip) -> bool:
    """Another voice reads the same words."""
    if earlier.found_start_word is None or earlier.found_end_word is None:
        return False
    before = transcript.words[earlier.found_start_word : earlier.found_end_word + 1]
    now = transcript.words[clip.start_word : clip.end_word + 1]
    return [word.text for word in before] == [word.text for word in now]


def _keep_edits(transcript: Transcript, earlier: Clip, edit: ClipEdit, clip: Clip) -> None:
    """What the user changed points at words, and the same words now have other numbers."""
    moved = clip.start_word - (earlier.found_start_word or 0)
    edit.word_edits = {index + moved: text for index, text in edit.word_edits.items()}
    edit.kept_pauses = [index + moved for index in edit.kept_pauses]
    edit.kept_fillers = [index + moved for index in edit.kept_fillers]
    store.upsert_clip_edit(edit)
    if earlier.user_trimmed:
        first, last = earlier.start_word + moved, earlier.end_word + moved
        words = transcript.words
        store.trim_made_clip(
            clip.id,
            first,
            last,
            max(clip.start_s, words[first].start - 0.1)
            if first > clip.start_word
            else clip.start_s,
            min(clip.end_s, words[last].end + 0.3) if last < clip.end_word else clip.end_s,
        )


def _keep_comments(earlier: Clip, clip: Clip) -> None:
    """Comments of the user stand at a time of the project: the same part of the new one."""
    edit = store.get_clip_edit(clip.id)
    if not edit or earlier.found_start_s is None or earlier.found_end_s is None:
        return
    before = max(0.1, earlier.found_end_s - earlier.found_start_s)
    share = (clip.end_s - clip.start_s) / before
    parts = [
        replace(part, at_s=round(clip.start_s + (part.at_s - earlier.found_start_s) * share, 3))
        if part.place == "over"
        else part
        for part in edit.voice.parts
    ]
    if parts != edit.voice.parts:
        edit.voice = replace(edit.voice, parts=parts)
        store.upsert_clip_edit(edit)


def _first_look(creation: Creation, clip_id: str) -> ClipEdit:
    """The picture fills the frame already, and the pauses have the right length."""
    look = creation.options.look
    captions = look.captions if look else None
    # Of a company, or of what somebody is invited to.
    name = creation.plan.facts.name if creation.plan.facts else ""
    return ClipEdit(
        clip_id=clip_id,
        caption_style=load_settings().export.caption_style,
        caption_position=_CAPTIONS[captions] if captions else None,
        framing=Framing("center"),
        pauses="keep",
        # With real pictures it is in them, where it is said.
        title_card=TitleCard("start", name)
        if name and creation.plan.style != "realistic"
        else TitleCard(),
    )


def _transcript(job_id: str, language: str) -> Transcript:
    file = editing.transcript_file(job_id)
    return Transcript.load(file) if file.is_file() else Transcript(language=language, source="made")


def _append(transcript: Transcript, spoken: Spoken, start_s: float) -> None:
    first = len(transcript.words)
    transcript.words += [
        Word(word.text, round(word.start + start_s, 3), round(word.end + start_s, 3))
        for word in spoken.words
    ]
    for a, b in zip(spoken.first_words, spoken.first_words[1:], strict=False):
        if b > a:
            words = transcript.words[first + a : first + b]
            text = " ".join(word.text for word in words)
            transcript.segments.append(
                Segment(text, words[0].start, words[-1].end, first + a, first + b - 1)
            )


def _length(sound: Path) -> float:
    with wave.open(str(sound)) as opened:
        return opened.getnframes() / RATE


def _join_sounds(sounds: list[Path], target: Path) -> None:
    with wave.open(str(target), "wb") as output:
        for number, sound in enumerate(sounds):
            with wave.open(str(sound)) as opened:
                if not number:
                    output.setparams(opened.getparams())
                while samples := opened.readframes(RATE):
                    output.writeframes(samples)


def _remove_older(source: Source, current: Path) -> None:
    """Earlier versions of the file. One that is in use goes with the next video."""
    if exports.is_busy_with(source.id):
        return
    for file in current.parent.glob("source*.mp4"):
        if file != current:
            try:
                file.unlink(missing_ok=True)
            except OSError as exc:  # the player has it open on Windows
                log.info("An older file of a project stays for now (%s).", type(exc).__name__)
