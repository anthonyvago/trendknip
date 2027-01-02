"""Recordings of the user's own voice (docs/API.md, "Your own voice")."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from .. import disk, paths, recordings
from ..db import store
from ..errors import JobCancelled, describe, is_disk_full
from ..recordings import BadRecording, Recording
from ..security import Security
from ..threads import run_in, voices
from .errors import api_error, disk_full
from .schemas import PathIn
from .uploads import receive_file

router = APIRouter(tags=["voice"])


class VoiceWordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    start: float
    end: float


class RecordingOut(BaseModel):
    id: str
    duration_s: float
    words: list[VoiceWordOut]
    #: Why there are no words, as an error code.
    words_error: str | None
    #: Signed.
    url: str


def _out(job_id: str, recording: Recording, request: Request) -> RecordingOut:
    security: Security = request.app.state.security
    return RecordingOut(
        id=recording.id,
        duration_s=recording.duration_s,
        words=[VoiceWordOut.model_validate(word) for word in recording.words],
        words_error=recording.words_error,
        url=security.sign(f"/media/voice/{job_id}/{recording.id}"),
    )


@router.get("/api/jobs/{job_id}/voice")
async def list_recordings(job_id: str, request: Request) -> list[RecordingOut]:
    await _known(job_id)
    found = await asyncio.to_thread(recordings.list_for_job, job_id)
    return [_out(job_id, recording, request) for recording in found]


@router.post("/api/jobs/{job_id}/voice", status_code=201)
async def add_file(job_id: str, payload: PathIn, request: Request) -> RecordingOut:
    """Use an audio file the user chose in the system dialog. Answers when its text is there."""
    await _known(job_id)
    file = Path(payload.path)
    if not file.is_absolute() or not await asyncio.to_thread(file.is_file):
        raise api_error(404, "file_missing", "The file does not exist.")
    return _out(job_id, await _work(lambda: recordings.add(job_id, file)), request)


@router.post("/api/jobs/{job_id}/voice/upload", status_code=201)
async def add_recording(job_id: str, request: Request) -> RecordingOut:
    """The same for what the user recorded in the app, as form data."""
    await _known(job_id)
    size = request.headers.get("content-length", "")
    if not size.isdigit() or int(size) > recordings.MAX_BYTES:
        raise api_error(422, "voice_too_long", "The recording is too large.")
    try:
        with recordings.workspace() as folder:
            received = folder / "upload"
            await receive_file(request, received)
            return _out(job_id, await _work(lambda: recordings.add(job_id, received)), request)
    except OSError as exc:
        if is_disk_full(exc):
            raise _no_space() from exc
        raise


@router.post("/api/jobs/{job_id}/voice/{recording_id}/transcribe")
async def transcribe_again(job_id: str, recording_id: str, request: Request) -> RecordingOut:
    """Try again to write down what is said, after an error."""
    recording = await asyncio.to_thread(recordings.get, job_id, recording_id)
    if recording is None or store.get_job(job_id) is None:
        raise api_error(404, "media_missing", "The recording is gone.")
    done = await _work(lambda: recordings.transcribe_again(job_id, recording))
    return _out(job_id, done, request)


@router.get("/media/voice/{job_id}/{recording_id}")
async def recording_sound(job_id: str, recording_id: str) -> FileResponse:
    await _known(job_id)
    file = await asyncio.to_thread(recordings.sound_of, job_id, recording_id)
    if file is None:
        raise api_error(404, "media_missing", "The recording is gone.")
    return FileResponse(file, media_type="audio/wav")


def _no_space() -> HTTPException:
    return disk_full(disk.space_for(paths.work_dir(), recordings.ROOM_BYTES))


async def _known(job_id: str) -> None:
    if await asyncio.to_thread(store.get_job, job_id) is None:
        raise api_error(404, "not_found", "There is no such job.")


async def _work(work: Callable[[], Recording]) -> Recording:
    try:
        return await run_in(voices, work)
    except BadRecording as exc:
        if exc.code == "disk_full":
            raise _no_space() from exc
        status = {"media_missing": 404}.get(exc.code, 422)
        raise api_error(status, exc.code, str(exc)) from exc
    except JobCancelled as exc:
        raise api_error(503, "voice_stopped", "The app closes.") from exc
    except OSError as exc:
        if is_disk_full(exc):
            raise _no_space() from exc
        raise api_error(422, "cannot_read", describe(exc)) from exc
