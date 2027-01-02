"""Clips: the ranked list, editing, and what the preview needs."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any

from fastapi import APIRouter

from .. import own_clips, recordings
from ..create import project
from ..db import store
from ..db.models import Clip, Framing, Job, TitleCard, Voice, VoicePart
from ..pipeline import captions, editing, pauses
from ..pipeline.framing import crop_path_for, frame_again
from ..pipeline.framing_turns import Urgency
from ..pipeline.runner import JobWorkspace
from ..pipeline.transcript import Transcript, Word
from ..threads import framing, run_in
from .errors import api_error
from .schemas import (
    ClipOut,
    ClipPatchIn,
    FillerOut,
    PauseOut,
    TranscriptWordOut,
    VoiceModel,
    WordRangeIn,
)

EDIT_FIELDS = {
    *("caption_style", "caption_position", "ratio", "framing", "word_edits"),
    *("pauses", "kept_pauses", "cut_fillers", "kept_fillers"),
    *("logo", "title_card", "voice"),
}

router = APIRouter(prefix="/api", tags=["clips"])


async def list_clips_for_job(job_id: str) -> list[ClipOut]:
    def load() -> list[ClipOut]:
        if store.get_job(job_id) is None:
            raise api_error(404, "not_found", "There is no such job.")
        return [_clip_out(clip) for clip in store.list_clips(job_id)]

    return await asyncio.to_thread(load)


@router.get("/clips/{clip_id}")
async def get_clip(clip_id: str) -> ClipOut:
    return await asyncio.to_thread(lambda: _clip_out(_get(clip_id)))


@router.patch("/clips/{clip_id}")
async def patch_clip(clip_id: str, payload: ClipPatchIn) -> ClipOut:
    try:
        return await asyncio.to_thread(_patch, clip_id, payload)
    except editing.BadRange as exc:
        raise api_error(422, "bad_range", str(exc)) from exc
    except captions.UnknownStyle as exc:
        raise api_error(422, "unknown_style", str(exc)) from exc


@router.get("/clips/{clip_id}/words")
async def clip_words(clip_id: str, context_s: float = 0) -> list[TranscriptWordOut]:
    """The words of a clip, with those around it for making it longer."""
    return await asyncio.to_thread(_words, clip_id, max(0.0, context_s))


@router.get("/jobs/{job_id}/words")
async def job_words(job_id: str) -> list[TranscriptWordOut]:
    """The whole transcript, for choosing a part by hand."""

    def load() -> list[TranscriptWordOut]:
        words = _job_transcript(_find_job(job_id).id).words
        return [_word_out(index, word) for index, word in enumerate(words)]

    return await asyncio.to_thread(load)


@router.post("/jobs/{job_id}/clips", status_code=201)
async def create_clip(job_id: str, payload: WordRangeIn) -> ClipOut:
    """Make a clip of a part the user chose. A search that found nothing is then finished."""

    def create() -> ClipOut:
        job = _find_job(job_id)
        found_nothing = job.status == "failed" and job.error_code == "no_clips"
        if job.status != "done" and not found_nothing:
            raise api_error(409, "job_not_done", "The analysis has not finished.")
        transcript = _job_transcript(job.id)
        clip = own_clips.create(job, transcript, payload.start_word, payload.end_word)
        if found_nothing:
            store.update_job(job.id, status="done", progress=1.0, error=None, error_code=None)
        return _clip_out(clip)

    try:
        return await asyncio.to_thread(create)
    except editing.BadRange as exc:
        raise api_error(422, "bad_range", str(exc)) from exc


@router.get("/jobs/{job_id}/pauses")
async def job_pauses(job_id: str) -> list[PauseOut]:
    """Every pause that can be cut out, in the whole video, so trimming needs no new list."""
    if await asyncio.to_thread(store.get_job, job_id) is None:
        raise api_error(404, "not_found", "There is no such job.")
    found = await asyncio.to_thread(pauses.of_job, job_id)
    return [PauseOut.model_validate(pause) for pause in found.pauses]


@router.get("/jobs/{job_id}/fillers")
async def job_fillers(job_id: str) -> list[FillerOut]:
    """Every filler word that can be cut out, in the whole video."""
    if await asyncio.to_thread(store.get_job, job_id) is None:
        raise api_error(404, "not_found", "There is no such job.")
    found = await asyncio.to_thread(pauses.of_job, job_id)
    return [FillerOut.model_validate(filler) for filler in found.fillers]


@router.get("/clips/{clip_id}/crop-path")
async def clip_crop_path(clip_id: str) -> dict[str, Any]:
    """The same crop path the export uses. Automatic framing can take a while the first time."""
    return await run_in(framing, _crop_path, clip_id)


@router.get("/caption-styles")
async def caption_styles() -> list[captions.CaptionStyle]:
    return await asyncio.to_thread(captions.list_styles)


# --------------------------------------------------------------------------
# Blocking work
# --------------------------------------------------------------------------


def _get(clip_id: str) -> Clip:
    clip = store.get_clip(clip_id)
    if clip is None:
        raise api_error(404, "not_found", "There is no such clip.")
    return clip


def _find_job(job_id: str) -> Job:
    job = store.get_job(job_id)
    if job is None:
        raise api_error(404, "not_found", "There is no such job.")
    return job


def _clip_out(clip: Clip) -> ClipOut:
    edit = editing.edit_for(clip, store.get_job(clip.job_id))
    return ClipOut.of(clip, edit=edit, exports=store.list_exports(clip.id))


def _transcript(clip: Clip) -> Transcript:
    return _job_transcript(clip.job_id)


def _job_transcript(job_id: str) -> Transcript:
    file = editing.transcript_file(job_id)
    if not file.is_file():
        raise api_error(409, "media_missing", "The transcript of this clip is gone.")
    return Transcript.load(file)


def _patch(clip_id: str, patch: ClipPatchIn) -> ClipOut:
    with editing.lock:
        clip = _get(clip_id)
        given = patch.model_fields_set
        edit = editing.edit_for(clip, store.get_job(clip.job_id))
        clip_changes: dict[str, Any] = {}

        # Check everything before saving anything.
        if given & {"start_word", "end_word", "start_s", "end_s"}:
            clip_changes = _new_range(clip, patch)
        if patch.caption_style is not None:
            edit = replace(edit, caption_style=captions.get_style(patch.caption_style).id)
        if "caption_position" in given:
            edit = replace(edit, caption_position=patch.caption_position)
        if patch.ratio is not None:
            edit = replace(edit, ratio=patch.ratio)
        if patch.framing is not None:
            if patch.framing.mode == "auto" != edit.framing.mode:
                # Choosing it anew is how to get the framing of a newer version of the app.
                frame_again(clip, JobWorkspace(clip.job_id))
            edit = replace(edit, framing=Framing(**patch.framing.model_dump()))
        if "logo" in given:
            edit = replace(edit, logo=patch.logo)
        if patch.title_card is not None:
            text = captions.clean_text(patch.title_card.text or "") or None
            edit = replace(edit, title_card=TitleCard(patch.title_card.show, text))
        if patch.word_edits is not None:
            word_edits = editing.clean_word_edits(patch.word_edits, _transcript(clip).words)
            edit = replace(edit, word_edits=word_edits)
        if patch.pauses is not None:
            edit = replace(edit, pauses=patch.pauses)
        if patch.kept_pauses is not None:
            kept = editing.clean_kept_pauses(patch.kept_pauses, _transcript(clip))
            edit = replace(edit, kept_pauses=kept)
        if patch.cut_fillers is not None:
            edit = replace(edit, cut_fillers=patch.cut_fillers)
        if patch.kept_fillers is not None:
            kept = editing.clean_kept_fillers(patch.kept_fillers, _transcript(clip))
            edit = replace(edit, kept_fillers=kept)

        if patch.voice is not None:
            edit = replace(edit, voice=_voice(clip, patch.voice))

        if given & EDIT_FIELDS:
            store.upsert_clip_edit(edit)
        # A clip without a title would be a blank line everywhere, so an empty one changes nothing.
        title = captions.clean_text(patch.title or "") or None
        store.update_clip(
            clip_id,
            title=title,
            status=patch.status,
            clear_captions=patch.clear_captions,
            **clip_changes,
        )
        return _clip_out(_get(clip_id))


def _voice(clip: Clip, wanted: VoiceModel) -> Voice:
    parts = []
    for part in wanted.parts:
        recording = recordings.get(clip.job_id, part.recording)
        if recording is None:
            raise api_error(422, "voice_missing", "There is no such recording.")
        edits = editing.clean_word_edits(part.word_edits, recording.words)
        at_s = part.at_s if part.place == "over" else 0.0
        parts.append(VoicePart(recording.id, part.place, recording.duration_s, at_s, edits))
    return Voice(parts, wanted.script)


def _new_range(clip: Clip, patch: ClipPatchIn) -> dict[str, Any]:
    transcript = _transcript(clip)
    first, last = clip.start_word, clip.end_word
    if patch.start_s is not None or patch.end_s is not None:
        by_time = editing.words_for_range(
            transcript,
            clip.start_s if patch.start_s is None else patch.start_s,
            clip.end_s if patch.end_s is None else patch.end_s,
        )
        first = first if patch.start_s is None else by_time[0]
        last = last if patch.end_s is None else by_time[1]
    first = first if patch.start_word is None else patch.start_word
    last = last if patch.end_word is None else patch.end_word

    if (first, last) == (clip.start_word, clip.end_word):
        return {}
    if not (_is_reachable(clip, first) and _is_reachable(clip, last)):
        raise editing.BadRange("That is in another video.")
    job = store.get_job(clip.job_id)
    source = store.get_source(job.source_id) if job else None
    duration_s = source.duration_s if source else transcript.duration
    start_s, end_s = editing.range_for_words(transcript, first, last, duration_s=duration_s)
    # Back at the word the analysis chose, the cut is again in the silence it found.
    if clip.found_start_s is not None and first == clip.found_start_word:
        start_s = clip.found_start_s
    if clip.found_end_s is not None and last == clip.found_end_word:
        end_s = clip.found_end_s
    return {
        "start_word": first,
        "end_word": last,
        "start_s": start_s,
        "end_s": end_s,
        "user_trimmed": True,
    }


def _word_out(index: int, word: Word, edits: dict[int, str] | None = None) -> TranscriptWordOut:
    original = word.text.strip()
    text = original if edits is None else edits.get(index, original)
    return TranscriptWordOut(
        index=index, text=text, original=original, start=word.start, end=word.end
    )


def _words(clip_id: str, context_s: float) -> list[TranscriptWordOut]:
    clip = _get(clip_id)
    edits = editing.edit_for(clip, None).word_edits
    start_s, end_s = clip.start_s - context_s, clip.end_s + context_s
    return [
        _word_out(index, word, edits)
        for index, word in enumerate(_transcript(clip).words)
        if clip.start_word <= index <= clip.end_word
        or (context_s and word.end > start_s and word.start < end_s and _is_reachable(clip, index))
    ]


def _is_reachable(clip: Clip, index: int) -> bool:
    """Next to a video that the app made stands another story, which no trim may reach."""
    if clip.provider != project.PROVIDER:
        return True
    return (clip.found_start_word or 0) <= index <= (clip.found_end_word or 0)


def _crop_path(clip_id: str) -> dict[str, Any]:
    clip = _get(clip_id)
    job = store.get_job(clip.job_id)
    source = store.get_source(job.source_id) if job else None
    if source is None:
        raise api_error(409, "media_missing", "The source of this clip is gone.")
    edit = editing.edit_for(clip, job)
    return crop_path_for(
        clip,
        source,
        _transcript(clip),
        ratio=edit.ratio,
        framing=edit.framing,
        workspace=JobWorkspace(clip.job_id),
        urgency=Urgency.OPEN,
    ).to_dict()
