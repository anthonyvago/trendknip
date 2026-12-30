"""Projects and clips for the interface tests, without models or a real analysis.

Answers the routes of docs/API.md ("Sources, jobs, and clips") from memory, around
a small video that FFmpeg generates at the start. The analysis and the export are
short simulations. The name of an imported file chooses the outcome: ``no-speech``
fails the first time, ``broken`` cannot be read.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
from collections.abc import AsyncIterator
from itertools import count
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sse_starlette.sse import EventSourceResponse

from trendknip import api, paths
from trendknip.api.errors import api_error
from trendknip.pipeline.reframe.croppath import target_crop_size

router = APIRouter()

WIDTH, HEIGHT, DURATION_S, SCENE_S = 480, 270, 85, 12
ASPECTS = {"9:16": (9, 16), "1:1": (1, 1), "16:9": (16, 9)}
STAGES = ["prepare", "transcribe", "highlights", "reframe", "captions"]
STAGE_STEPS = 4
STEP_S = 0.12

SPEECH = """
Iedereen vraagt mij hoe je een bedrijf begint zonder geld. Mijn antwoord is altijd hetzelfde.
Begin klein. Heel klein. Mijn eerste klant betaalde vijftig euro en ik was de koning te rijk!
Weet je wat het probleem is met grote plannen? Ze voelen als vooruitgang, maar je verkoopt niets.
In 2019 had ik een plan van veertig pagina's, en nul klanten. Nul. Toen heb ik het weggegooid.
De volgende dag belde ik tien mensen op. Drie zeiden ja, en één van hen is nog steeds klant.
Dus als je morgen wilt beginnen, bel dan vandaag iemand op. Vraag wat ze nodig hebben.
En luister dan echt. Niet praten, maar luisteren. Dat is het hele geheim, eerlijk waar.
Mensen willen geen product, ze willen dat hun probleem verdwijnt. Dat besef veranderde alles.
Vorig jaar draaiden we een miljoen omzet met vier mensen. Zonder investeerder, zonder kantoor.
Zou ik het anders doen als ik opnieuw mocht beginnen? Ja. Ik zou veel eerder nee zeggen.
"""


def _words() -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    now = 1.0
    for index, text in enumerate(SPEECH.split()):
        length = 0.16 + 0.045 * len(text)
        words.append(
            {"index": index, "text": text, "original": text}
            | {"start": round(now, 3), "end": round(now + length, 3)}
        )
        now += length + (0.55 if text[-1] in ".!?" else 0.04)
    return words


WORDS = _words()
SENTENCE_STARTS = [0] + [w["index"] + 1 for w in WORDS if w["original"][-1] in ".!?"]

sources: dict[str, dict[str, Any]] = {}
jobs: dict[str, dict[str, Any]] = {}
clips: dict[str, dict[str, Any]] = {}
tasks: dict[str, dict[str, Any]] = {}
background: set[asyncio.Task[None]] = set()
_ids = count(1)


def _id(kind: str) -> str:
    return f"{kind}{next(_ids)}"


def _media() -> Path:
    return paths.root() / "e2e"


def _make_video() -> None:
    """Someone on the left, then on the right, so a wrong frame is easy to see."""
    folder = _media()
    folder.mkdir(parents=True, exist_ok=True)
    scenes = []
    for test, centre, wall, shirt in (
        ("lt", "0.27", "0x31485f", "0xd9772b"),
        ("gte", "0.70", "0x4a3f57", "0x3d9a8b"),
    ):
        enabled = f"enable='{test}(t,{SCENE_S})'"
        middle = f"iw*{centre}+15*sin(2*PI*t/{SCENE_S})"
        scenes += [
            f"drawbox=0:0:iw:ih:{wall}:fill:{enabled}",
            f"drawbox=x='{middle}-45':y=158:w=90:h=112:c={shirt}:t=fill:{enabled}",
            f"drawbox=x='{middle}-24':y=82:w=48:h=64:c=0xe8b58c:t=fill:{enabled}",
        ]

    def ffmpeg(*args: str) -> None:
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=folder, check=True)

    seconds = str(2 * SCENE_S)
    ffmpeg(
        *("-f", "lavfi", "-i", f"color=black:s={WIDTH}x{HEIGHT}:r=12:d={seconds}"),
        *("-f", "lavfi", "-i", f"sine=frequency=220:beep_factor=4:duration={seconds}"),
        *("-vf", ",".join(scenes), "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8"),
        # More threads wait for each other on a busy computer.
        *("-threads", "1"),
        *("-g", "12", "-b:v", "300k", "-c:a", "libopus", "-b:a", "32k", "scenes.webm"),
    )
    ffmpeg(
        *("-stream_loop", "-1", "-i", "scenes.webm", "-c", "copy"),
        *("-t", str(DURATION_S), "video.webm"),
    )
    ffmpeg("-ss", "3", "-i", "video.webm", "-frames:v", "1", "thumbnail.jpg")


def _add_source(title: str, filename: str, day: int = 30) -> dict[str, Any]:
    source = {"id": _id("source"), "type": "upload", "title": title, "url": None}
    source |= {"video_id": None, "filename": filename, "channel": None}
    source |= {"duration_s": float(DURATION_S), "width": WIDTH, "height": HEIGHT, "fps": 12.0}
    source |= {"has_audio": True, "has_video": True, "file_state": "present"}
    source |= {"size_bytes": 48_000_000, "created_at": f"2026-12-{day}T10:00:00+00:00"}
    source |= {"rights": None}
    sources[source["id"]] = source
    return source


def _add_job(source: dict[str, Any], provider: str = "quick", **fields: Any) -> dict[str, Any]:
    job = {"id": _id("job"), "source_id": source["id"], "status": "queued", "current_stage": ""}
    job |= {"progress": 0.0, "error_code": None, "error": None, "provider": provider}
    job |= {"created_at": source["created_at"], "updated_at": source["created_at"]}
    job |= {"started_at": None, "finished_at": None} | fields
    jobs[job["id"]] = job
    return job


def _add_clips(job: dict[str, Any], sentences: list[tuple[int, int]]) -> None:
    """Clips from the first sentence up to, but not including, the last one."""
    ai = "Opent met een herkenbare vraag en eindigt met een concrete les."
    reason = "quick:question,number" if job["provider"] == "quick" else ai
    for rank, (first, last) in enumerate(sentences, start=1):
        start, end = SENTENCE_STARTS[first], SENTENCE_STARTS[last] - 1
        text = [word["original"] for word in WORDS[start : end + 1]]
        clip = {"id": _id("clip"), "job_id": job["id"], "rank": rank, "provider": job["provider"]}
        clip |= {"title": " ".join(text[:7]).rstrip(".,!?"), "hook": " ".join(text[:9])}
        clip |= {"score": 97 - 6 * rank, "status": "candidate", "reason": reason}
        clip |= {"caption_style": "bold_pop", "caption_position": None, "ratio": "9:16"}
        clip |= {"framing": {"mode": "auto", "x": 0.5, "y": 0.5}, "word_edits": {}, "exports": []}
        _set_range(clip, start, end)
        clips[clip["id"]] = clip


def _set_range(clip: dict[str, Any], start: int, end: int) -> None:
    if not 0 <= start <= end < len(WORDS):
        raise api_error(422, "bad_range", "The range is outside the transcript.")
    clip |= {"start_word": start, "end_word": end}
    clip |= {"start_s": WORDS[start]["start"], "end_s": WORDS[end]["end"]}
    clip["duration_s"] = round(clip["end_s"] - clip["start_s"], 3)


def _seed() -> None:
    done = {"status": "done", "progress": 1.0}
    interview = _add_source("Ondernemen zonder investeerder", "interview.mp4", 29)
    ranges = [(0, 7), (5, 11), (10, 14), (19, 24), (14, 19)]
    _add_clips(_add_job(interview, "anthropic", **done), ranges)
    podcast = _add_source("Podcast aflevering 12", "podcast.mp4", 27)
    _add_clips(_add_job(podcast, "quick", **done), [(4, 9), (14, 18), (21, 24)])
    lecture = _add_source("Lezing over luisteren", "lezing.mp4", 26)
    failed = {"status": "failed", "current_stage": "highlights", "error_code": "ai_bad_key"}
    _add_job(lecture, "openai", progress=0.4, **failed)


def _job_out(request: Request, job: dict[str, Any]) -> dict[str, Any]:
    return job | {
        "clip_count": sum(clip["job_id"] == job["id"] for clip in clips.values()),
        "thumbnail_url": request.app.state.security.sign("/media/e2e/thumbnail.jpg"),
        "source": sources.get(job["source_id"]),
    }


def _get(table: dict[str, dict[str, Any]], key: str) -> dict[str, Any]:
    if key not in table:
        raise api_error(404, "not_found", "Not found.")
    return table[key]


def _in_background(work: Any) -> None:
    task = asyncio.create_task(work)
    background.add(task)
    task.add_done_callback(background.discard)


# -- Sources -----------------------------------------------------------------


def _import(name: str) -> dict[str, Any]:
    path = Path(name)
    if path.suffix.lower() not in (".mp4", ".mov", ".webm"):
        raise api_error(415, "unsupported_format", "Not a supported format.")
    if "broken" in path.stem:
        raise api_error(422, "unreadable_media", "The file cannot be read.")
    return _add_source(path.stem, path.name)


@router.post("/api/sources/import", status_code=201)
async def import_source(path: str = Body(embed=True)) -> dict[str, Any]:
    return _import(path)


@router.post("/api/sources/upload", status_code=201)
async def upload_source(file: UploadFile) -> dict[str, Any]:
    return _import(file.filename or "")


@router.post("/api/sources/{source_id}/subtitles")
async def attach_subtitles(source_id: str, path: str = Body(embed=True)) -> dict[str, Any]:
    if not path.endswith(".srt"):
        raise api_error(422, "bad_subtitles", "Not an .srt file.")
    return _get(sources, source_id)


@router.get("/api/sources")
async def list_sources() -> list[dict[str, Any]]:
    return sorted(sources.values(), key=lambda source: source["created_at"], reverse=True)


@router.delete("/api/sources/{source_id}", status_code=204)
async def delete_source(source_id: str) -> Response:
    _get(sources, source_id)
    own = [job for job in jobs.values() if job["source_id"] == source_id]
    if any(job["status"] in ("queued", "running") for job in own):
        raise api_error(409, "busy", "The analysis is still running.")
    for job in own:
        for clip in [clip for clip in clips.values() if clip["job_id"] == job["id"]]:
            del clips[clip["id"]]
        del jobs[job["id"]]
    del sources[source_id]
    return Response(status_code=204)


# -- Jobs --------------------------------------------------------------------


async def _analyse(job: dict[str, Any], fails: bool) -> None:
    job |= {"status": "running", "error_code": None}
    first = STAGES.index(job["current_stage"] or STAGES[0])
    for number, stage in enumerate(STAGES[first:], start=first):
        for step in range(STAGE_STEPS + 1):
            if job["status"] != "running":
                return
            done = step / STAGE_STEPS
            job |= {"current_stage": stage, "progress": (number + done) / len(STAGES)}
            job["stage_progress"] = done
            await asyncio.sleep(STEP_S)
        if fails and stage == "transcribe":
            job |= {"status": "failed", "error_code": "no_speech"}
            return
    _add_clips(job, [(0, 7), (5, 11), (14, 19)])
    job |= {"status": "done", "progress": 1.0}


@router.post("/api/jobs", status_code=201)
async def create_job(request: Request, source_id: str = Body(embed=True)) -> dict[str, Any]:
    source = _get(sources, source_id)
    job = _add_job(source)
    _in_background(_analyse(job, "no-speech" in source["filename"]))
    return _job_out(request, job)


@router.get("/api/jobs")
async def list_jobs(request: Request) -> list[dict[str, Any]]:
    oldest_first = sorted(jobs.values(), key=lambda job: job["created_at"])
    return [_job_out(request, job) for job in reversed(oldest_first)]


@router.get("/api/jobs/{job_id}")
async def get_job(request: Request, job_id: str) -> dict[str, Any]:
    return _job_out(request, _get(jobs, job_id))


@router.get("/api/jobs/{job_id}/events")
async def job_events(request: Request, job_id: str) -> EventSourceResponse:
    job = _get(jobs, job_id)

    async def stream() -> AsyncIterator[dict[str, str]]:
        yield {"event": "snapshot", "data": json.dumps(_job_out(request, job))}
        while job["status"] in ("queued", "running"):
            data = {"stage": job["current_stage"], "overall": job["progress"]}
            data["stage_progress"] = job.get("stage_progress", 0.0)
            yield {"event": "progress", "data": json.dumps(data)}
            await asyncio.sleep(STEP_S)
        data = {"error_code": job["error_code"], "error": job["error"]}
        yield {"event": job["status"], "data": json.dumps(data)}

    return EventSourceResponse(stream())


@router.post("/api/jobs/{job_id}/cancel")
async def cancel_job(request: Request, job_id: str) -> dict[str, Any]:
    job = _get(jobs, job_id)
    job["status"] = "cancelled"
    return _job_out(request, job)


@router.post("/api/jobs/{job_id}/retry")
async def retry_job(request: Request, job_id: str) -> dict[str, Any]:
    job = _get(jobs, job_id)
    job |= {"status": "queued", "error_code": None}
    _in_background(_analyse(job, fails=False))
    return _job_out(request, job)


@router.get("/api/jobs/{job_id}/clips")
async def list_clips(job_id: str) -> list[dict[str, Any]]:
    return [clip for clip in clips.values() if clip["job_id"] == job_id]


@router.get("/api/jobs/{job_id}/media")
async def job_media(request: Request, job_id: str) -> dict[str, Any]:
    _get(jobs, job_id)
    video_url = request.app.state.security.sign("/media/e2e/video.webm")
    return {"video_url": video_url, "progress": None}


@router.get("/media/e2e/{name}")
async def media(name: str) -> FileResponse:
    return FileResponse(_media() / Path(name).name)


# -- Clips -------------------------------------------------------------------


@router.get("/api/clips/{clip_id}")
async def get_clip(clip_id: str) -> dict[str, Any]:
    return _get(clips, clip_id)


@router.patch("/api/clips/{clip_id}")
async def patch_clip(clip_id: str, edits: dict[str, Any]) -> dict[str, Any]:
    clip = _get(clips, clip_id)
    if "start_word" in edits:
        _set_range(clip, edits.pop("start_word"), edits.pop("end_word"))
    clip |= edits
    return clip


@router.get("/api/clips/{clip_id}/words")
async def clip_words(clip_id: str, context_s: float = 30) -> list[dict[str, Any]]:
    clip = _get(clips, clip_id)
    first, last = clip["start_s"] - context_s, clip["end_s"] + context_s
    return [
        word | {"text": clip["word_edits"].get(str(word["index"]), word["original"])}
        for word in WORDS
        if first <= word["end"] and word["start"] <= last
    ]


@router.get("/api/clips/{clip_id}/crop-path")
async def crop_path(clip_id: str) -> dict[str, Any]:
    clip = _get(clips, clip_id)
    width, height = target_crop_size(WIDTH, HEIGHT, *ASPECTS[clip["ratio"]])
    segments, now = [], clip["start_s"]
    while now < clip["end_s"]:
        scene = int(now // SCENE_S)
        end = min((scene + 1) * SCENE_S, clip["end_s"])
        centre = WIDTH * (0.70 if scene % 2 else 0.27)
        x = min(max(0.0, centre - width / 2), WIDTH - width)
        segment = {"start_s": now - clip["start_s"], "end_s": end - clip["start_s"]}
        segment |= {"width": width, "height": height, "fit": False, "strategy": "track"}
        segment["keyframes"] = [
            {"t": segment["start_s"], "x": max(0.0, x - 6), "y": (HEIGHT - height) / 2},
            {"t": segment["end_s"], "x": min(WIDTH - width, x + 6), "y": (HEIGHT - height) / 2},
        ]
        segments.append(segment)
        now = end
    return {"source_width": WIDTH, "source_height": HEIGHT, "segments": segments}


async def _render(task: dict[str, Any], clip: dict[str, Any]) -> None:
    task["status"] = "running"
    for step in range(10):
        if task["status"] != "running":
            return
        task["progress"] = step / 10
        await asyncio.sleep(0.15)
    path = paths.exports_dir() / f"{clip['title']}.mp4"
    export = {"id": _id("export"), "clip_id": clip["id"], "path": str(path)}
    export |= {"filename": path.name, "exists": True, "ratio": clip["ratio"]}
    export |= {"style": clip["caption_style"], "size_bytes": 9_400_000}
    export |= {"created_at": "2026-12-30T10:00:00+00:00"}
    clip |= {"exports": [export, *clip["exports"]], "status": "exported"}
    task |= {"status": "done", "progress": 1.0, "export": export}


@router.post("/api/clips/{clip_id}/export", status_code=202)
async def export_clip(clip_id: str) -> dict[str, Any]:
    clip = _get(clips, clip_id)
    task = {"id": _id("task"), "clip_id": clip_id, "status": "queued", "progress": 0.0}
    task |= {"error_code": None, "export": None}
    tasks[task["id"]] = task
    _in_background(_render(task, clip))
    return task


@router.get("/api/exports/tasks")
async def list_tasks() -> list[dict[str, Any]]:
    return list(tasks.values())


@router.post("/api/exports/tasks/{task_id}/cancel")
async def cancel_task(task_id: str) -> dict[str, Any]:
    task = _get(tasks, task_id)
    task["status"] = "cancelled"
    return task


# -- Caption styles ----------------------------------------------------------

# Remove these once the real route follows the contract.
_STYLE = {"builtin": True, "font": "Anton", "outline": "#000000", "shadow": 0.0, "bold": False}
_STYLE |= {"primary": "#FFFFFF", "all_caps": True, "position": 0.24, "words_per_line": 4}
_STYLE |= {"scale_percent": 100, "box": None, "css_font_scale": 0.576901}
CAPTION_STYLES: list[dict[str, Any]] = [
    _STYLE
    | {"id": "bold_pop", "name": "Bold Pop", "size": 0.062, "accent": "#FFE500"}
    | {"outline_width": 5.0, "animation": "scale", "scale_percent": 118},
    _STYLE
    | {"id": "karaoke_fill", "name": "Karaoke Fill", "size": 0.058, "accent": "#31E981"}
    | {"outline_width": 4.0, "animation": "karaoke", "words_per_line": 5},
    _STYLE
    | {"id": "clean_lower", "name": "Clean Lower", "size": 0.034, "accent": None}
    | {"outline_width": 2.0, "shadow": 1.0, "animation": "none", "words_per_line": 8}
    | {"font": "Inter", "all_caps": False, "position": 0.1, "css_font_scale": 0.699215},
    _STYLE
    | {"id": "boxed", "name": "Boxed", "size": 0.052, "accent": "#FF4D4D"}
    | {"outline_width": 0.0, "animation": "scale"}
    | {"box": {"color": "#000000", "opacity": 0.88}},
]


@router.get("/api/caption-styles")
async def caption_styles() -> list[dict[str, Any]]:
    return CAPTION_STYLES


def install() -> None:
    _make_video()
    _seed()
    # First match wins, so these answer before the real routes.
    api.api_router.routes[:0] = router.routes
