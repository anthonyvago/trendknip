"""Pipeline orchestration.

Runs a job stage by stage, writing each stage's artifacts into
``work/{job_id}/``. Because every stage's output is a file on disk, a retry
skips everything already done and resumes at the stage that failed — which
matters when stage two took eleven minutes and stage three hit a rate limit.

The runner does the work and reports progress. Whether a job counts as done,
failed, or cancelled is up to the queue.
"""

from __future__ import annotations

import asyncio
import json
import logging
import wave
from collections.abc import Callable, Coroutine
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .. import addresses, files, models, paths, rights
from ..config import ExportSettings, Settings
from ..db import store
from ..db.models import Clip, Framing, Job, Source
from ..db.models import Transcript as TranscriptRow
from ..errors import JobCancelled, JobError
from ..importers import ImportFailed, ImportRequest, refusals, run_import, website_of
from ..jobs import lanes
from ..jobs.lanes import Need
from ..providers import LLMProvider, build_provider, detection_config
from . import Stage, captions, ffmpeg, framing, highlights, prepare, quick, transcribe
from .pace import Pace
from .prepare import Silence
from .transcript import Transcript

log = logging.getLogger(__name__)

#: Weight of each stage in the overall progress bar. Rough proportions of wall
#: time on a mid-range machine; transcription dominates.
STAGE_WEIGHTS: dict[Stage, float] = {
    Stage.PREPARE: 0.05,
    Stage.TRANSCRIBE: 0.60,
    Stage.HIGHLIGHTS: 0.13,
    Stage.REFRAME: 0.20,
    Stage.CAPTIONS: 0.02,
}

#: Share of the bar for a download, for a source without a file.
DOWNLOAD_WEIGHT = 0.2

#: How often a cancellation is checked while waiting for a provider.
_POLL_S = 0.25


@dataclass
class ProgressEvent:
    stage: Stage
    #: Progress within the stage, 0..1.
    stage_progress: float
    #: Progress across the whole job, 0..1.
    overall: float
    #: Explains an unusual wait, such as a model download (docs/API.md).
    detail: str | None = None
    #: How long this step still takes, or None while nobody can tell.
    seconds_left: float | None = None
    #: What an AI is doing, with the model and the server that does it.
    thinking: dict[str, Any] | None = None


ProgressHandler = Callable[[ProgressEvent], None]

#: Waits until a stage may use what it needs, and keeps that for the ``with`` block.
Enter = Callable[[Stage, Need], AbstractContextManager[None]]

#: Import errors that say "leave me alone", so the next video of that website waits.
REFUSALS = ("youtube_refused", "site_refused")

#: How many projects may ask one AI service at once. The number of open questions has a
#: limit of its own, for all projects together (``providers/limits.py``).
JOBS_PER_SERVICE = 3


def _weights(*, download: bool) -> dict[Stage, float]:
    if not download:
        return STAGE_WEIGHTS
    rest = {stage: weight * (1 - DOWNLOAD_WEIGHT) for stage, weight in STAGE_WEIGHTS.items()}
    return {Stage.DOWNLOAD: DOWNLOAD_WEIGHT, **rest}


class JobWorkspace:
    """Paths for one job's intermediate artifacts."""

    def __init__(self, job_id: str) -> None:
        self.root = paths.job_work_dir(job_id)
        self.root.mkdir(parents=True, exist_ok=True)

    @property
    def audio(self) -> Path:
        return self.root / "audio.wav"

    @property
    def transcript(self) -> Path:
        return self.root / "transcript.json"

    @property
    def silences(self) -> Path:
        return self.root / "silences.json"

    @property
    def answers(self) -> Path:
        """What an AI service answered per part of the transcript."""
        return self.root / "answers"


class PipelineRunner:
    """Executes one job."""

    def __init__(
        self,
        job: Job,
        source: Source,
        *,
        on_progress: ProgressHandler | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        enter: Enter = lambda _stage, _need: nullcontext(),
    ) -> None:
        self.job = job
        self.source = source
        #: What the user had set when starting the job, not what is set now.
        self.settings = Settings.model_validate(job.settings)
        self.on_progress = on_progress
        self.cancelled = cancelled
        self._enter = enter
        self._transcript: Transcript | None = None
        self._provider: LLMProvider | None = None
        self.workspace = JobWorkspace(job.id)
        self._weights = _weights(download=source.file_state != "present")
        self._current = Stage.PREPARE
        self._completed_weight = 0.0
        self._overall = 0.0
        self._pace = Pace()
        self._detail: str | None = None

    def run(self) -> list[Clip]:
        """Run every stage that has no result yet and return the clips.

        Raises :class:`JobCancelled` soon after ``cancelled`` turns true.
        """
        files.remove_temporary(self.workspace.root)
        try:
            # The API asks the same before it creates a job. This is the last gate.
            rights.check_rights(self.source)
            if self.source.file_state != "present":
                self._stage(Stage.DOWNLOAD, self._download_needs, self._download)
            silences = self._stage(Stage.PREPARE, lambda: lanes.PREPARE, self._prepare)
            transcript = self._stage(Stage.TRANSCRIBE, self._speech_needs, self._transcribe)
            clips = self._stage(
                Stage.HIGHLIGHTS,
                self._highlights_need,
                lambda: self._find_highlights(transcript, silences),
            )
            self._stage(
                Stage.REFRAME,
                lambda: lanes.FRAMING if self.source.has_video else lanes.NOTHING,
                lambda: self._reframe(clips, transcript),
            )
            self._stage(Stage.CAPTIONS, lambda: lanes.NOTHING, self._choose_captions)
        except ffmpeg.Cancelled as exc:
            raise JobCancelled("The job was cancelled.") from exc
        return clips

    # -- progress ----------------------------------------------------------

    def _stage[T](self, stage: Stage, needs: Callable[[], Need], work: Callable[[], T]) -> T:
        """Wait for a turn and do the work. ``needs`` finds out what there is to do."""
        self._stop_if_cancelled()
        self._current = stage
        with self._enter(stage, needs()):
            self._pace.restart(0.0)
            self._report(0.0)
            result = work()
            self._completed_weight += self._weights[stage]
            self._emit(1.0, self._completed_weight)
        return result

    def _stop_if_cancelled(self) -> None:
        if self.cancelled():
            raise JobCancelled("The job was cancelled.")

    def _report(self, fraction: float, detail: str | None = None) -> None:
        fraction = max(0.0, min(1.0, fraction))
        if detail != self._detail:  # a download has a speed of its own
            self._detail = detail
            self._pace.restart(fraction)
        left = None if detail else self._pace.seconds_left(fraction)
        self._emit(fraction, self._overall_at(fraction), detail, left)

    def _overall_at(self, fraction: float) -> float:
        return self._completed_weight + self._weights[self._current] * fraction

    def _report_thinking(self, provider: LLMProvider, now: highlights.Thinking) -> None:
        fraction = (now.part - 1 + now.share) / now.parts
        self._emit(
            fraction,
            self._overall_at(fraction),
            "thinking",
            now.seconds_left,
            {
                "part": now.part,
                "parts": now.parts,
                "seconds": round(now.seconds),
                "model": provider.model,
                "server": addresses.origin(provider.address),
            },
        )

    def _emit(
        self,
        fraction: float,
        overall: float,
        detail: str | None = None,
        seconds_left: float | None = None,
        thinking: dict[str, Any] | None = None,
    ) -> None:
        # Transcription starts over on the processor when the GPU fails; the
        # bar waits for it instead of running backwards.
        self._overall = max(self._overall, min(1.0, overall))
        store.update_job(
            self.job.id, current_stage=self._current.value, progress=round(self._overall, 4)
        )
        if self.on_progress:
            self.on_progress(
                ProgressEvent(
                    self._current, fraction, self._overall, detail, seconds_left, thinking
                )
            )

    # -- stages ------------------------------------------------------------

    def _download_needs(self) -> Need:
        return lanes.download_from(website_of(self.source), self.source.id)

    def _download(self) -> None:
        # The wait can have been long, so with what the user has chosen by now. Another
        # analysis of the same video can have brought the file.
        self._read_source()
        if self.source.file_state == "present":
            return
        rights.check_download(self.source)
        website = website_of(self.source)
        download = run_import(ImportRequest(source=self.source), self._report)
        try:
            self.source = asyncio.run(self._until_cancelled(download))
        except ImportFailed as exc:
            if exc.code in REFUSALS:
                # While this job still has its place, so the next download does not slip through.
                refusals.refused(website)
            raise
        refusals.accepted(website)

    def _reuse[T](self, artifact: Path, load: Callable[[Path], T]) -> T | None:
        """Load what an earlier run left behind, or None when that has to be made again.

        A damaged file, for example after a power cut, is removed. Otherwise every
        retry would run into it.
        """
        if not artifact.exists():
            return None
        try:
            return load(artifact)
        except Exception as exc:
            log.warning("%s is damaged (%s); redoing it.", artifact.name, type(exc).__name__)
            artifact.unlink(missing_ok=True)
            return None

    def _prepare(self) -> list[Silence]:
        source = Path(self.source.path)
        if not source.is_file():
            raise JobError("media_missing", "The source file is gone.")

        if self._reuse(self.workspace.audio, _check_wav) is None:
            prepare.extract_audio(
                source,
                self.workspace.audio,
                duration_s=self.source.duration_s,
                on_progress=self._report,
                cancelled=self.cancelled,
            )
        silences = self._reuse(self.workspace.silences, _load_silences)
        if silences is None:
            silences = prepare.detect_silences(
                self.workspace.audio,
                duration_s=self.source.duration_s,
                cancelled=self.cancelled,
            )
            files.write_text(self.workspace.silences, json.dumps([asdict(s) for s in silences]))
        return silences

    def _read_source(self) -> None:
        source = store.get_source(self.source.id)
        if source is None:
            raise JobError("media_missing", "The source is gone.")
        self.source = source

    def _speech_needs(self) -> Need:
        self._read_source()
        self._transcript = self._reuse(self.workspace.transcript, _load_transcript)
        has_text = self._transcript is not None or self.source.subtitles_path
        if has_text:
            return lanes.NOTHING
        # Without AI the framing follows at once. Otherwise the computer would stand still
        # while a service thinks.
        at_once = self.job.provider == quick.PROVIDER_NAME and self.source.has_video
        return lanes.SPEECH_AND_ON if at_once else lanes.SPEECH

    def _transcribe(self) -> Transcript:
        self._read_source()  # the user can have added subtitles during the wait
        transcript = self._transcript
        if transcript is None:
            # Clips point at words by number, so they belong to one transcript.
            store.replace_clips(self.job.id, [])
            transcript = self._new_transcript()
            transcript.save(self.workspace.transcript)

        # Also after a resume: the app may have stopped between the two writes.
        store.upsert_transcript(
            TranscriptRow(
                job_id=self.job.id,
                json_path=str(self.workspace.transcript),
                language=transcript.language,
                model=transcript.model,
                has_diarization=transcript.has_diarization,
                word_count=len(transcript.words),
                source=transcript.source,
            )
        )
        return transcript

    def _new_transcript(self) -> Transcript:
        if self.source.subtitles_path:
            return transcribe.load_subtitles(
                Path(self.source.subtitles_path), duration_s=self.source.duration_s
            )
        return transcribe.transcribe(
            self.workspace.audio,
            self.settings.whisper,
            on_progress=self._report,
            cancelled=self.cancelled,
        )

    def _highlights_need(self) -> Need:
        if self.job.provider == quick.PROVIDER_NAME or store.list_clips(self.job.id):
            return lanes.NOTHING
        self._provider = provider = build_provider(self.job.provider, self.settings)
        provider.check_ready()
        if addresses.is_this_computer(provider.address):
            # A model here wants the same processor and memory as the speech recognition.
            return lanes.MODEL_HERE
        # Someone's own server has as much trouble with two projects as this computer.
        own = provider.concurrency == 1 or addresses.is_private(provider.address)
        server = addresses.origin(provider.address)
        return lanes.ask_server(server, jobs=1 if own else JOBS_PER_SERVICE)

    def _find_highlights(self, transcript: Transcript, silences: list[Silence]) -> list[Clip]:
        if existing := store.list_clips(self.job.id):
            return existing

        config = detection_config(self.settings)

        provider = self._provider
        if provider is None:
            candidates = quick.select(transcript, config)
        else:
            detection = highlights.detect(
                transcript,
                provider,
                config,
                results=self.workspace.answers,
                # What the AI is doing says more, and already comes every few seconds.
                on_progress=lambda _: None,
                on_thinking=lambda now: self._report_thinking(provider, now),
            )
            candidates = asyncio.run(self._until_cancelled(detection))

        clips = highlights.build_clips(
            transcript,
            candidates,
            config,
            job_id=self.job.id,
            provider=self.job.provider,
            duration_s=self.source.duration_s,
            silences=silences,
        )
        if not clips:
            raise JobError("no_clips", "No part of the video stands out enough for a clip.")
        return store.replace_clips(self.job.id, clips)

    async def _until_cancelled[T](self, work: Coroutine[Any, Any, T]) -> T:
        task = asyncio.create_task(work)
        while not task.done():
            await asyncio.wait({task}, timeout=_POLL_S)
            if self.cancelled():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                self._stop_if_cancelled()
        return task.result()

    def _reframe(self, clips: list[Clip], transcript: Transcript) -> None:
        if not self.source.has_video:
            return
        try:
            models.ensure(models.FACE_LANDMARKER.id, cancelled=self.cancelled)
        except models.ModelDownloadError as exc:
            # A centred frame beats no clips at all, for example without internet.
            log.warning("Framing without face detection: %s", exc)

        for index, clip in enumerate(clips):
            self._stop_if_cancelled()
            framing.crop_path_for(
                clip,
                self.source,
                transcript,
                ratio=self.settings.export.ratio,
                framing=Framing(),
                workspace=self.workspace,
                cancelled=self.cancelled,
            )
            self._report((index + 1) / len(clips))

    def _choose_captions(self) -> None:
        """Settle the caption style that the clips read from the job.

        The chosen style can be gone by now, because users can delete their own.
        """
        try:
            captions.get_style(self.settings.export.caption_style)
        except ValueError:
            self.settings.export.caption_style = ExportSettings().caption_style
            store.update_job(self.job.id, settings=self.settings.model_dump(mode="json"))


def _check_wav(file: Path) -> Path:
    """Compare what the header promises with what is there."""
    with wave.open(str(file)) as audio:
        promised = audio.getnframes() * audio.getnchannels() * audio.getsampwidth()
    if promised == 0 or file.stat().st_size < promised:
        raise ValueError("The file is incomplete.")
    return file


def _load_silences(file: Path) -> list[Silence]:
    items = json.loads(file.read_text(encoding="utf-8"))
    return [Silence(float(item["start"]), float(item["end"])) for item in items]


def _load_transcript(file: Path) -> Transcript:
    transcript = Transcript.load(file)
    if not transcript.words:
        raise ValueError("The transcript is empty.")
    return transcript
