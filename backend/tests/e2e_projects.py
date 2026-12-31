"""Projects and clips for the interface tests.

Everything runs for real, from import to export, except what needs a model: the
transcript is written here, and the framing follows the two people in the generated
video. Finished and failed projects are there from the start, one of them without its
video file. A file with ``no-speech`` in its name fails the first time.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from media_files import write_voice

from trendknip import config, db, models, paths
from trendknip.api import api_router
from trendknip.db import rights_store, store
from trendknip.db.models import Clip, Job, Source, new_id
from trendknip.db.rights_store import Rights
from trendknip.errors import JobCancelled, JobError
from trendknip.pipeline import export, framing, transcribe
from trendknip.pipeline.reframe.croppath import (
    CropKeyframe,
    CropPath,
    CropSegment,
    target_crop_size,
)
from trendknip.pipeline.runner import JobWorkspace, PipelineRunner
from trendknip.pipeline.transcript import Transcript, Word

#: Projects that the tests make themselves.
BATCH = "Vier clips"
STORY_TITLE = "Het schilderij van opa"
EMPTY_TITLE = "Een rustig gesprek"
MADE = (BATCH, STORY_TITLE, EMPTY_TITLE)

WIDTH, HEIGHT, DURATION_S, SCENE_S = 480, 270, 85, 12
#: Where the people stand, as a fraction of the width.
LEFT, RIGHT = 0.27, 0.70

#: Files the tests can import, in the folder ``e2e`` of the data directory.
IMPORTABLE = (
    *("Eerste gesprek", "no-speech", "Lang verhaal", "Weg ermee", "Naar de AI", "Even weg"),
    *("Van begin tot eind", "Zonder AI", "Trage AI"),
    *("Reeks 1", "Reeks 2", "Reeks 3", "Apart 1", "Apart 2"),
)
#: Not the video that any clips came from.
OTHER_LENGTH = "Te kort"

TRANSCRIBE_STEPS = 10
STEP_S = 0.15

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
Zou ik het anders doen als ik opnieuw mocht beginnen? Ja. Ik zou veel eh, eerder nee zeggen.
"""


#: Starts with a run-up. The point is the sentence about the money.
STORY = """
Dus ja, nou, eh, het was eigenlijk een heel gewone dag, zeg maar.
Mijn opa kocht een schilderij op een rommelmarkt. Hij hing het in de badkamer, boven de wc.
Veertig jaar lang lachten we om dat lelijke ding. Toen hij overleed, stuurde ik een foto naar
een museum. Weken later stopte er een zwarte auto voor mijn huis.
Het schilderij bleek elf miljoen euro waard! Achterop stond een briefje van mijn opa.
Daarna hebben we koffie gedronken. Het weer was goed en de tafel stond buiten.
"""


def _transcript(speech: str = SPEECH) -> Transcript:
    words: list[Word] = []
    now = 1.0
    for text in speech.split():
        # Someone who hesitates stops for a moment on both sides.
        hesitates = 0.2 if text == "eh," else 0
        now += hesitates
        length = 0.16 + 0.045 * len(text)
        words.append(Word(text, round(now, 3), round(now + length, 3)))
        now += length + (0.55 if text[-1] in ".!?" else 0.04) + hesitates
    return Transcript(words=words, language="nl", model="script")


def _make_video(target: Path) -> None:
    """Someone on the left, then on the right, so a wrong frame is easy to see."""
    target.parent.mkdir(parents=True, exist_ok=True)
    filters = []
    for test, centre, wall, shirt in (
        ("lt", LEFT, "0x31485f", "0xd9772b"),
        ("gte", RIGHT, "0x4a3f57", "0x3d9a8b"),
    ):
        enabled = f"enable='{test}(mod(t,{2 * SCENE_S}),{SCENE_S})'"
        middle = f"iw*{centre}+15*sin(2*PI*t/{SCENE_S})"
        filters += [
            f"drawbox=0:0:iw:ih:{wall}:fill:{enabled}",
            f"drawbox=x='{middle}-45':y=158:w=90:h=112:c={shirt}:t=fill:{enabled}",
            f"drawbox=x='{middle}-24':y=82:w=48:h=64:c=0xe8b58c:t=fill:{enabled}",
        ]
    command = ["ffmpeg", "-v", "error", "-y"]
    command += ["-f", "lavfi", "-i", f"color=black:s={WIDTH}x{HEIGHT}:r=15:d={DURATION_S}"]
    command += ["-f", "lavfi", "-i", f"sine=frequency=220:beep_factor=4:duration={DURATION_S}"]
    command += ["-vf", ",".join(filters), "-pix_fmt", "yuv420p"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-g", "15", "-c:a", "aac", str(target)]
    subprocess.run(command, check=True)


# -- What needs a model ------------------------------------------------------


def _fake_transcribe(
    audio: Path,
    _settings: object,
    *,
    on_progress: Callable[[float, str | None], None],
    cancelled: Callable[[], bool],
) -> Transcript:
    for step in range(TRANSCRIBE_STEPS):
        if cancelled():
            raise JobCancelled("The job was cancelled.")
        on_progress(step / TRANSCRIBE_STEPS, None)
        time.sleep(STEP_S)

    job = store.get_job(audio.parent.name)
    source = store.get_source(job.source_id) if job else None
    first_time = audio.parent / "heard-nothing"
    if source and "no-speech" in (source.filename or "") and not first_time.exists():
        first_time.touch()
        raise JobError("no_speech", "No speech was detected in this audio.")
    return _transcript()


def _slow_without_transcription() -> None:
    """With subtitles the analysis takes a blink, too short to see its progress."""
    choose_captions = PipelineRunner._choose_captions

    def slowly(self: PipelineRunner) -> None:
        if self.source.title == "Eerste gesprek":
            time.sleep(TRANSCRIBE_STEPS * STEP_S)
        choose_captions(self)

    PipelineRunner._choose_captions = slowly  # type: ignore[method-assign]


def _fake_crop_path(
    _video: Path, *, start_s: float, end_s: float, aspect: tuple[int, int], **_: Any
) -> CropPath:
    width, height = target_crop_size(WIDTH, HEIGHT, *aspect)
    path = CropPath(source_width=WIDTH, source_height=HEIGHT)
    now = start_s
    while now < end_s:
        scene = int(now // SCENE_S)
        end = min((scene + 1) * SCENE_S, end_s)
        x = WIDTH * (RIGHT if scene % 2 else LEFT) - width / 2
        x = min(max(0.0, x), WIDTH - width)
        shot = CropSegment(now - start_s, end - start_s, width, height)
        shot.keyframes = [CropKeyframe(shot.start_s, x, (HEIGHT - height) / 2)]
        path.segments.append(shot)
        now = end
    return path


# -- Projects that are there from the start ----------------------------------


def _add_project(title: str, day: int, video: Path, provider: str, **job: Any) -> Job:
    source = Source(id=new_id(), type="upload", path="", title=title, filename=f"{title}.mp4")
    target = paths.source_media_dir(source.id) / "source.mp4"
    target.parent.mkdir(parents=True)
    shutil.copy(video, target)
    source.path = str(target)
    source.duration_s, source.fps = float(DURATION_S), 15.0
    source.width, source.height = WIDTH, HEIGHT
    source.size_bytes = target.stat().st_size
    source.created_at = f"2026-12-{day}T10:00:00+00:00"
    store.create_source(source)
    return store.create_job(
        Job(
            id=new_id(),
            source_id=source.id,
            provider=provider,
            settings=config.load().model_dump(mode="json"),
            created_at=source.created_at,
            **job,
        )
    )


def _add_clips(job: Job, sentences: list[tuple[int, int]], reason: str) -> None:
    """Each clip runs from the first sentence up to, but not including, the last."""
    transcript = _transcript()
    transcript.save(JobWorkspace(job.id).transcript)
    words = transcript.words
    # A quiet recording, with a pause after every sentence.
    write_voice(JobWorkspace(job.id).audio, [(word.start, word.end) for word in words])
    starts = [0, *(i + 1 for i in transcript.sentence_end_indices())]
    clips = []
    for rank, (first, last) in enumerate(sentences, start=1):
        start, end = starts[first], starts[last] - 1
        clip = Clip(id=new_id(), job_id=job.id, start_s=words[start].start, end_s=words[end].end)
        clip.rank, clip.score, clip.provider = rank, 97 - 6 * rank, job.provider
        clip.start_word, clip.end_word = start, end
        clip.title = transcript.text_between(start, start + 6).rstrip(".,!?")
        clip.hook = transcript.text_between(start, start + 8)
        clip.reason = reason
        clips.append(clip)
    store.replace_clips(job.id, clips)


def _seed(video: Path) -> None:
    db.init()
    interview = _add_project(
        "Ondernemen zonder investeerder", 29, video, "anthropic", status="done", progress=1.0
    )
    _add_clips(
        interview,
        [(0, 7), (5, 11), (10, 14), (19, 24), (14, 19)],
        "Opent met een herkenbare vraag en eindigt met een concrete les.",
    )
    podcast = _add_project("Podcast aflevering 12", 27, video, "quick", status="done", progress=1.0)
    _add_clips(podcast, [(4, 9), (14, 18), (21, 24)], "quick:question,number")
    _add_project(
        *("Lezing over luisteren", 26, video, "openai"),
        **{"status": "failed", "error_code": "ai_bad_key"},
        **{"current_stage": "highlights", "progress": 0.4},
    )


def _seed_cleaned_up(video: Path) -> None:
    """The clean-up after some weeks removed the file, not the clips."""
    title = "Gesprek met de boswachter"
    job = _add_project(title, 12, video, "quick", status="done", progress=1.0)
    _add_clips(job, [(4, 9), (14, 18)], "quick:question")
    source = store.get_source(job.source_id)
    assert source
    Path(source.path).unlink()
    store.update_source(replace(source, file_state="removed", size_bytes=0))
    rights = Rights("permission", note="Mail van 3 december", attribution="Boswachter Noor")
    rights_store.save(source.id, rights)


router = APIRouter(prefix="/api/test/projects")


@router.post("", status_code=204)
def add_archive(payload: dict[str, int]) -> None:
    """Many old projects without a video file, each with one approved clip."""
    transcript = _transcript()
    for number in range(payload["count"]):
        name = f"archive{number}"
        created = {"created_at": f"2025-01-01T00:{number // 60 % 60:02}:{number % 60:02}+00:00"}
        source = Source(name, "upload", "", f"Archief {number}", file_state="removed", **created)
        store.create_source(source)
        store.create_job(Job(name, name, status="done", **created))
        transcript.save(JobWorkspace(name).transcript)
        clip = Clip(name, name, 1.0, 5.0, rank=1, end_word=9, title=f"Fragment uit {number}")
        store.replace_clips(name, [replace(clip, status="kept")])


@router.post("/batch", status_code=204)
def add_batch(times: int = 1) -> None:
    """Four short clips, each with a pause. The third fails, see ``_failing_export``."""
    video = paths.root() / "e2e" / "video.mp4"
    job = _add_project(BATCH, 28, video, "anthropic", status="done", progress=1.0)
    _add_clips(job, [(4, 6), (5, 7), (6, 8), (7, 9)] * times, "")
    for clip in store.list_clips(job.id):
        store.update_clip(clip.id, title=f"Deel {clip.rank}")


@router.post("/story", status_code=204)
def add_story() -> None:
    """A clip that starts weakly and stops before the point, and a video without a clip."""
    video = paths.root() / "e2e" / "video.mp4"
    job = _add_project(STORY_TITLE, 28, video, "anthropic", status="done", progress=1.0)
    rights = Rights("permission", note="Mail van 5 mei", contribution=["voice", "own_material"])
    rights_store.save(job.source_id, rights)
    transcript = _transcript(STORY)
    transcript.save(JobWorkspace(job.id).transcript)
    words = transcript.words
    ends = transcript.sentence_end_indices()
    texts: dict[str, Any] = {
        "titles": [
            "Het lelijke schilderij boven de wc van opa",
            "Waarom een museum mij terugbelde",
            "Elf miljoen euro voor een lelijk schilderij",
        ],
        "opening_text": "Dit hing boven de wc",
        "payoff_word": ends[6],
    }

    def clip(rank: int, first: int, last: int, **fields: Any) -> Clip:
        times = {"start_s": words[first].start, "end_s": words[last].end}
        chosen = {"start_word": first, "end_word": last, "provider": "anthropic"}
        return Clip(new_id(), job.id, rank=rank, **times, **chosen, **fields)

    store.replace_clips(
        job.id,
        [
            clip(1, 0, ends[4], title=texts["titles"][0], score=88, **texts),
            clip(2, ends[0] + 1, ends[7], title="Opa kocht een schilderij van", score=81),
            clip(3, ends[8] + 1, ends[9], title="Koffie in de tuin", score=34),
        ],
    )

    failed = {"status": "failed", "error_code": "no_clips", "current_stage": "highlights"}
    empty = _add_project(EMPTY_TITLE, 27, video, "quick", progress=0.6, **failed)
    transcript.save(JobWorkspace(empty.id).transcript)
    rights_store.save(empty.source_id, Rights("own"))


@router.delete("", status_code=204)
def remove_archive() -> None:
    for source in store.list_sources():
        if source.id.startswith("archive") or source.title in MADE:
            shutil.rmtree(paths.source_media_dir(source.id), ignore_errors=True)
            store.delete_source(source.id)


def _failing_export() -> None:
    export_clip = export.export_clip

    def fail_sometimes(request: export.ExportRequest, **options: Any) -> Path:
        if request.name.startswith("Deel 3"):
            raise export.ExportError("export_failed", "This clip always fails.")
        return export_clip(request, **options)

    export.export_clip = fail_sometimes


def install() -> None:
    _failing_export()
    api_router.include_router(router)
    models.ensure = lambda *_args, **_kwargs: paths.models_dir()
    transcribe.transcribe = _fake_transcribe  # type: ignore[assignment]
    framing.build_crop_path = _fake_crop_path  # type: ignore[assignment]
    _slow_without_transcription()

    paths.ensure_layout()
    video = paths.root() / "e2e" / "video.mp4"
    _make_video(video)
    for name in IMPORTABLE:
        shutil.copy(video, video.with_name(f"{name}.mp4"))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-t", "5", "-c", "copy"]
        + [str(video.with_name(f"{OTHER_LENGTH}.mp4"))],
        check=True,
    )
    subtitles = "1\n00:00:01,000 --> 00:00:40,000\n" + " ".join(SPEECH.split()[:80]) + "\n"
    video.with_name("gesprek.srt").write_text(subtitles, encoding="utf-8")
    _seed(video)
    _seed_cleaned_up(video)
