"""Speech recognition with faster-whisper (CTranslate2), on an NVIDIA card or the processor."""

from __future__ import annotations

import logging
import os
import sys
import wave
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

from ... import system
from ...config import WhisperSettings
from ...cuda import ensure_cuda_libraries
from ...errors import JobCancelled, describe
from ...privacy import load_onnxruntime
from ...system import GPUInfo
from ..transcript import Segment, Transcript, Word
from . import memory, process, windows
from .windows import RATE, Span

log = logging.getLogger(__name__)

#: More threads than this hardly help CTranslate2 and make the computer sluggish.
MAX_CPU_THREADS = 8

#: Whisper's own limits: text that repeats itself, and text it is not sure of.
MAX_COMPRESSION = 2.4
MIN_LOG_PROBABILITY = -1.0


def cpu() -> GPUInfo:
    return GPUInfo(accel="cpu", supported_compute_types=system.query_compute_types("cpu"))


def resolve_compute(settings: WhisperSettings, gpu: GPUInfo) -> tuple[str, str]:
    """Return the ``(device, compute_type)`` to run Whisper with.

    An explicit ``settings.compute_type`` wins, but only if the device actually
    supports it. An override the backend will reject fails at model load with a
    message that points at cuDNN rather than at the setting, so an unsupported
    override is warned about and ignored rather than honoured into a crash.
    """
    override = settings.compute_type
    if not override:
        return gpu.device, gpu.compute_type

    supported = gpu.supported_compute_types
    if supported and override not in supported:
        log.warning(
            "whisper.compute_type is set to %r, which %s does not support "
            "(supported: %s). Using %r instead.",
            override,
            gpu.device,
            ", ".join(sorted(supported)),
            gpu.compute_type,
        )
        return gpu.device, gpu.compute_type

    return gpu.device, override


class FasterWhisperEngine:
    """In a process of its own, so it can be stopped at once and its memory comes back."""

    def transcribe(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        *,
        on_progress: Callable[[float], None],
        cancelled: Callable[[], bool],
    ) -> Transcript:
        gpu = system.gpu() if settings.use_gpu else cpu()
        hearing = process.Hearing(Transcript(language=settings.language, model=model.name))

        def run_on(device: GPUInfo) -> Transcript:
            name, compute_type = resolve_compute(settings, device)
            batch = memory.batch_for(model.name, device)
            while True:
                order = process.Order(audio, model, name, compute_type, batch)
                try:
                    return process.run(order, hearing, on_progress, cancelled)
                except process.Stopped as exc:
                    if batch == 1 or not (exc.out_of_memory or name == "cpu"):
                        raise
                    # What was heard so far stays, so this only costs the last batch.
                    batch //= 2
                    log.warning("Transcription stopped (%s); batches of %d.", exc, batch)

        if gpu.device == "cpu":
            return run_on(gpu)
        try:
            return run_on(gpu)
        except JobCancelled:
            raise
        except Exception as exc:
            # A missing CUDA library or too little memory only shows up while
            # running. Slower is better than nothing.
            log.warning("Transcription on the GPU failed (%s); using the processor.", describe(exc))
            return run_on(cpu())


# --------------------------------------------------------------------------
# Inside the process
# --------------------------------------------------------------------------


@dataclass
class Heard:
    """What was said in a batch of pieces."""

    words: list[Word] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)


class Listener:
    """Whisper on one device, for one recording."""

    def __init__(self, audio: Path, model: Path, device: str, compute_type: str) -> None:
        whisper_model = import_whisper()
        from faster_whisper import BatchedInferencePipeline

        self._whisper = whisper_model(
            str(model),
            device=device,
            compute_type=compute_type,
            cpu_threads=min(MAX_CPU_THREADS, os.cpu_count() or 4),
            local_files_only=True,
        )
        self._batches = BatchedInferencePipeline(self._whisper)
        self._samples = load_audio(audio)
        self.duration_s = len(self._samples) / RATE
        self.pieces = windows.find(self._samples)

    def language(self) -> str:
        """The language of the first half minute of speech."""
        speech = [self._cut(piece) for piece in self.pieces[:4]]
        if not speech:
            return ""
        found: str = self._whisper.detect_language(np.concatenate(speech))[0]
        return found

    def hear(self, pieces: Sequence[Span], language: str) -> Heard:
        segments, _ = self._batches.transcribe(
            self._samples,
            language=language,
            word_timestamps=True,
            clip_timestamps=[{"start": start, "end": end} for start, end in pieces],
            batch_size=len(pieces),
        )
        found: dict[int, list[Any]] = {index: [] for index in range(len(pieces))}
        # The library names a piece by the frame at which it starts.
        rate = self._whisper.frames_per_second
        starts = [int(int(start * RATE) / RATE * rate) for start, _ in pieces]
        for segment in segments:
            found[starts.index(segment.seek)].append(segment)

        heard = Heard()
        for index, piece in enumerate(pieces):
            if any(_is_doubtful(segment) for segment in found[index]):
                self._add(heard, piece, self._again(piece, language), offset=piece[0])
            else:
                self._add(heard, piece, found[index])
        return heard

    def _again(self, piece: Span, language: str) -> Iterator[Any]:
        """Slower, with the ways that Whisper has to get out of a loop or a wild guess."""
        segments, _ = self._whisper.transcribe(
            self._cut(piece),
            language=language,
            word_timestamps=True,
            condition_on_previous_text=False,
        )
        yield from segments

    def _cut(self, piece: Span) -> np.ndarray:
        return self._samples[int(piece[0] * RATE) : int(piece[1] * RATE)]

    @staticmethod
    def _add(heard: Heard, piece: Span, segments: Any, *, offset: float = 0.0) -> None:
        for segment in segments:
            words = [
                Word(
                    text,
                    round(min(float(word.start) + offset, piece[1]), 2),
                    round(min(float(word.end) + offset, piece[1]), 2),
                )
                for word in segment.words or []
                if (text := word.word.strip())
            ]
            if not words:
                continue
            first = len(heard.words)
            heard.words += words
            heard.segments.append(
                Segment(
                    text=segment.text.strip(),
                    start=words[0].start,
                    end=words[-1].end,
                    first_word=first,
                    last_word=len(heard.words) - 1,
                )
            )


def _is_doubtful(segment: Any) -> bool:
    return bool(
        segment.compression_ratio > MAX_COMPRESSION or segment.avg_logprob < MIN_LOG_PROBABILITY
    )


def import_whisper() -> Any:
    """Import faster-whisper, which takes some preparation, and return its model class."""
    # Before faster-whisper pulls in CTranslate2, which looks for CUDA at import.
    ensure_cuda_libraries()
    _stand_in_for_pyav()
    load_onnxruntime()  # finds the parts with speech
    from faster_whisper import WhisperModel

    return WhisperModel


def _stand_in_for_pyav() -> None:
    """Let faster-whisper import PyAV, which the app does not ship.

    It only uses PyAV to open files, and here it always gets samples. PyAV would add a
    second FFmpeg of 100 MB with GPL parts, inside this process instead of next to it.
    """
    sys.modules.setdefault("av", ModuleType("av"))


def load_audio(path: Path) -> np.ndarray:
    """Read a 16 kHz mono WAV file."""
    with wave.open(str(path)) as audio:
        samples = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
    return samples.astype(np.float32) / 32768
