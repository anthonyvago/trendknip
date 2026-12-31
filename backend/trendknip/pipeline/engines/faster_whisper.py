"""Speech recognition with faster-whisper (CTranslate2), on an NVIDIA card or the processor."""

from __future__ import annotations

import logging
import os
import sys
import wave
from collections.abc import Callable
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

log = logging.getLogger(__name__)

#: More threads than this hardly help CTranslate2 and make the computer sluggish.
MAX_CPU_THREADS = 8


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
    def transcribe(
        self,
        audio: Path,
        model: Path,
        settings: WhisperSettings,
        *,
        on_progress: Callable[[float], None],
        cancelled: Callable[[], bool],
    ) -> Transcript:
        def run_on(device: GPUInfo) -> Transcript:
            name, compute_type = resolve_compute(settings, device)
            return run(audio, model, settings.language, name, compute_type, on_progress, cancelled)

        gpu = system.gpu() if settings.use_gpu else cpu()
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


def run(
    audio: Path,
    model: Path,
    language: str,
    device: str,
    compute_type: str,
    on_progress: Callable[[float], None],
    cancelled: Callable[[], bool],
    *,
    on_ready: Callable[[], None] = lambda: None,
) -> Transcript:
    """Transcribe on one device, without a second attempt.

    ``on_ready`` is called when the model is loaded.
    """
    whisper_model = import_whisper()

    log.info("Transcribing with %s on %s (%s).", model.name, device, compute_type)
    whisper = whisper_model(
        str(model),
        device=device,
        compute_type=compute_type,
        cpu_threads=min(MAX_CPU_THREADS, os.cpu_count() or 4),
        local_files_only=True,
    )
    if cancelled():
        raise JobCancelled("Transcription cancelled.")
    on_ready()

    segments, info = whisper.transcribe(
        load_audio(audio),
        language=language or None,
        word_timestamps=True,
        # Trims long silences before decoding, which both speeds things up and
        # stops Whisper hallucinating text into empty audio.
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )

    transcript = Transcript(language=info.language, model=model.name, source="whisper")
    for segment in segments:
        if cancelled():
            raise JobCancelled("Transcription cancelled.")
        first_word = len(transcript.words)
        for word in segment.words or []:
            if text := word.word.strip():
                transcript.words.append(Word(text, float(word.start), float(word.end)))
        transcript.segments.append(
            Segment(
                text=segment.text.strip(),
                start=float(segment.start),
                end=float(segment.end),
                first_word=first_word,
                last_word=max(first_word, len(transcript.words) - 1),
            )
        )
        if info.duration:
            on_progress(min(1.0, segment.end / info.duration))
    return transcript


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
