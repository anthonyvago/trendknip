"""faster-whisper on the graphics chip of a Mac with Apple Silicon.

Only for who turns it on (``use_apple_gpu``). This part of CTranslate2 is new and still
called experimental by its makers, and how much it helps differs per computer and model. So
it has to prove itself first: the first long recording starts with a trial, in which the
processor and the chip both transcribe the same minute.
The chip is only used when it is clearly faster and hears the same words at the same times.
The answer is remembered per model, version, and computer.
"""

from __future__ import annotations

import difflib
import json
import logging
import platform
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import wave
import zlib
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from typing import IO, Any, Literal, get_args

import numpy as np

from ... import files, paths, system
from ...config import WhisperSettings
from ...errors import JobCancelled, describe
from ..transcript import Transcript
from . import faster_whisper
from .faster_whisper import FasterWhisperEngine

log = logging.getLogger(__name__)

WORKER = Path(__file__).with_name("apple_gpu_worker.py")
POLL_S = 0.2
RATE = 16_000

#: Passes the trial, but stops with an error later in a recording (CTranslate2 4.9.5,
#: measured with scripts/measure_speech.py).
BROKEN = {"large-v3-turbo"}

#: A trial takes time as well, so not for a recording that is done quickly anyway.
MIN_RECORDING_S = 300
TRIAL_S = 60
#: Where to look for speech for the trial.
SEARCH_S = 600

#: The chip has to be this many times as fast.
MIN_GAIN = 1.25
#: Fewer words than this prove nothing.
MIN_WORDS = 40
#: Rounding differs a little between the two, so a doubtful word can come out differently.
MIN_SAME_WORDS = 0.9
MAX_MEDIAN_S = 0.05
MAX_P95_S = 0.3

#: Text that compresses better than this repeats itself. Whisper uses the same limit.
MAX_COMPRESSION = 2.4


class AppleGpuEngine:
    def transcribe(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        *,
        on_progress: Callable[[float], None],
        cancelled: Callable[[], bool],
    ) -> Transcript:
        if self._is_better(audio, model, settings, cancelled):
            try:
                transcript = run(audio, model, settings.language, on_progress, cancelled)
                if not _looks_wrong(transcript):
                    return transcript
                log.warning("The graphics chip gave strange text; using the processor.")
            except JobCancelled:
                raise
            except Exception as exc:
                log.warning("The graphics chip failed (%s); using the processor.", describe(exc))
                _remember(model.name, Answer("failed"))
        return FasterWhisperEngine().transcribe(
            audio, model, settings, on_progress=on_progress, cancelled=cancelled
        )

    def _is_better(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        cancelled: Callable[[], bool],
    ) -> bool:
        known = answer(model.name)
        if known is not None:
            return known.outcome == "chip"
        samples = faster_whisper.load_audio(audio)
        if len(samples) < MIN_RECORDING_S * RATE:
            return False
        try:
            trial = compare(samples, model, settings, cancelled)
        except JobCancelled:
            raise
        except Exception as exc:
            log.warning("The trial of the graphics chip failed: %s", describe(exc))
            _remember(model.name, Answer("failed"))
            return False
        if trial is None:
            return False
        log.info("Trial of the graphics chip: %s", trial)
        _remember(model.name, Answer(trial.outcome, trial.gain))
        return trial.outcome == "chip"


# --------------------------------------------------------------------------
# The trial
# --------------------------------------------------------------------------

#: Use the chip, or why not: hardly faster, other words or times, or an error.
Outcome = Literal["chip", "slower", "different", "failed"]


@dataclass(frozen=True)
class Answer:
    outcome: Outcome
    gain: float | None = None


@dataclass(frozen=True)
class Trial:
    gain: float
    same_words: float
    median_s: float
    p95_s: float

    @property
    def outcome(self) -> Outcome:
        if self.gain < MIN_GAIN:
            return "slower"
        same = (
            self.same_words >= MIN_SAME_WORDS
            and self.median_s <= MAX_MEDIAN_S
            and self.p95_s <= MAX_P95_S
        )
        return "chip" if same else "different"

    def __str__(self) -> str:
        return (
            f"{self.gain:.1f} times as fast, {self.same_words:.0%} the same words, "
            f"times differ {self.median_s * 1000:.0f} ms (median) and "
            f"{self.p95_s * 1000:.0f} ms (95th percentile)"
        )


def compare(
    samples: np.ndarray, model: Path, settings: WhisperSettings, cancelled: Callable[[], bool]
) -> Trial | None:
    """Transcribe a minute with speech on both. None when there is too little speech."""
    start = _first_speech(samples[: SEARCH_S * RATE])
    if start is None:
        return None
    part = samples[start : start + TRIAL_S * RATE]
    with tempfile.TemporaryDirectory() as folder:
        audio = Path(folder, "trial.wav")
        with wave.open(str(audio), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", ""))
            file.writeframes((part * 32768).astype("<i2").tobytes())

        clock = _Clock()
        processor = faster_whisper.cpu()
        ours = faster_whisper.run(
            audio,
            model,
            settings.language,
            processor.device,
            processor.compute_type,
            lambda _: None,
            cancelled,
            on_ready=clock.start,
        )
        processor_s = clock.seconds()
        if len(ours.words) < MIN_WORDS:
            return None
        theirs = run(
            audio, model, settings.language, lambda _: None, cancelled, on_ready=clock.start
        )
        return judge(ours, theirs, gain=processor_s / clock.seconds())


class _Clock:
    """Measures without loading the model, which counts for little in a long recording."""

    def start(self) -> None:
        self._started = time.perf_counter()

    def seconds(self) -> float:
        return time.perf_counter() - self._started


def _first_speech(samples: np.ndarray) -> int | None:
    faster_whisper.import_whisper()
    from faster_whisper.vad import get_speech_timestamps

    parts = get_speech_timestamps(samples)
    return parts[0]["start"] if parts else None


def judge(processor: Transcript, chip: Transcript, *, gain: float) -> Trial:
    ours, theirs = (
        [re.sub(r"\W", "", word.text.lower()) for word in transcript.words]
        for transcript in (processor, chip)
    )
    pairs = [
        (processor.words[block.a + index], chip.words[block.b + index])
        for block in difflib.SequenceMatcher(
            None, ours, theirs, autojunk=False
        ).get_matching_blocks()
        for index in range(block.size)
    ]
    apart = [abs(a.start - b.start) for a, b in pairs] + [abs(a.end - b.end) for a, b in pairs]
    return Trial(
        gain=gain,
        same_words=len(pairs) / max(len(processor.words), len(chip.words), 1),
        median_s=float(np.median(apart)) if apart else np.inf,
        p95_s=float(np.percentile(apart, 95)) if apart else np.inf,
    )


def _looks_wrong(transcript: Transcript) -> bool:
    """No text at all, or a piece that goes on repeating itself."""
    texts = [word.text for word in transcript.words]
    pieces = [" ".join(texts[at : at + 100]).encode() for at in range(0, len(texts), 100)]
    return not pieces or any(
        len(piece) / len(zlib.compress(piece)) > MAX_COMPRESSION for piece in pieces
    )


# --------------------------------------------------------------------------
# What earlier trials said
# --------------------------------------------------------------------------


def _file() -> Path:
    return paths.root() / "speech_trials.json"


def _key(model: str) -> str:
    libraries = " ".join(f"{name} {version(name)}" for name in ("ctranslate2", "faster-whisper"))
    return f"{model}, {libraries}, macOS {platform.mac_ver()[0]}, {system.gpu().name}"


def _read() -> dict[str, Any]:
    try:
        known = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return known if isinstance(known, dict) else {}


def answer(model: str) -> Answer | None:
    """How the chip does with a model on this computer. None before the trial."""
    if model in BROKEN:
        return Answer("failed")
    try:
        found = Answer(**_read()[_key(model)])
    except (KeyError, TypeError):
        return None
    return found if found.outcome in get_args(Outcome) else None


def _remember(model: str, found: Answer) -> None:
    # Only for this version of macOS and the libraries: an older answer is of no use.
    about = _key("")
    known = {key: value for key, value in _read().items() if key.endswith(about)}
    try:
        files.write_text(_file(), json.dumps({**known, _key(model): asdict(found)}, indent=2))
    except OSError as exc:
        log.warning("Could not store the trial: %s", describe(exc))


# --------------------------------------------------------------------------
# The process
# --------------------------------------------------------------------------


def run(
    audio: Path,
    model: Path,
    language: str,
    on_progress: Callable[[float], None],
    cancelled: Callable[[], bool],
    *,
    on_ready: Callable[[], None] = lambda: None,
    device: str = "mps",
    compute_type: str = "float16",
) -> Transcript:
    """Transcribe in a process of its own, so a crash of the driver does not end the app."""
    # -I ignores the user's Python settings, -B adds nothing to the signed app.
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(WORKER)]
    command += [str(audio), str(model), language, device, compute_type]
    # A file for errors: a pipe that nobody reads would block the process when full.
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors
        )
        assert process.stdout is not None
        try:
            for event in _events(process.stdout, cancelled):
                if "transcript" in event:
                    return Transcript.from_dict(event["transcript"])
                if "ready" in event:
                    on_ready()
                else:
                    on_progress(event["progress"])
            code = process.wait()
        finally:
            process.kill()
            process.wait()
        errors.seek(0)
        last = errors.read().decode("utf-8", errors="replace").strip().splitlines()[-1:]
    raise RuntimeError(f"The process stopped with code {code}. {' '.join(last)}")


def _events(pipe: IO[bytes], cancelled: Callable[[], bool]) -> Iterator[dict[str, Any]]:
    lines: queue.Queue[bytes] = queue.Queue()

    def read() -> None:
        with pipe:
            for line in pipe:
                lines.put(line)
        lines.put(b"")

    threading.Thread(target=read, daemon=True).start()
    while True:
        if cancelled():
            raise JobCancelled("Transcription cancelled.")
        try:
            line = lines.get(timeout=POLL_S)
        except queue.Empty:
            continue
        if not line:
            return
        yield json.loads(line)
