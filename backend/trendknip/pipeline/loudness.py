"""Bring the sound of a clip to one loudness.

-14 LUFS is what the platforms play at, so a clip that already has it is left alone by
them. Measuring first and then correcting changes the volume without pumping, which a
single pass of ``loudnorm`` does audibly.
"""

from __future__ import annotations

import contextlib
import json
import logging
import math
import wave
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Self

import numpy as np

from . import ffmpeg, splice, voice
from .splice import CHANNELS
from .timeline import Timeline
from .voice import Spoken

log = logging.getLogger(__name__)

SAMPLE_RATE = 48_000
#: Arguments for sound without a header, to write or to read, that numpy can work on.
RAW = ["-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS)]
#: What recordings of the user's voice are kept at. An export brings them to its target.
VOICE_LUFS = -14.0
TRUE_PEAK_DB = -1.5
LOUDNESS_RANGE = 11.0
#: The highest loudness range the filter accepts in every supported version.
MAX_LOUDNESS_RANGE = 20.0
#: A result further from the target than this gets a plain volume correction.
TOLERANCE_LU = 1.0
#: Below this there is only background noise, and making that loud helps nobody.
SILENT_BELOW_LUFS = -50.0


def normalise(
    source: Path,
    destination: Path,
    *,
    audio_index: int,
    timeline: Timeline,
    target_lufs: float,
    spoken: Sequence[Spoken] = (),
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Write the sound of a clip to a WAV file of exactly the length of the clip."""
    length_s = timeline.end_s - timeline.start_s
    clip = ["-ss", f"{timeline.start_s:.4f}", "-t", f"{length_s:.4f}", "-i", str(source)]
    # The silent track sets the length. Sound that starts late or stops early in the
    # source then keeps its place instead of moving to the start.
    track = (
        f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=duration={length_s:.4f}[silence];"
        f"[0:{audio_index}]aresample={SAMPLE_RATE}:async=1:first_pts=0,"
        "aformat=channel_layouts=stereo[sound];"
        "[silence][sound]amix=inputs=2:duration=first:normalize=0"
    )
    if timeline.cuts:
        # First, so the loudness is that of what remains.
        whole, tight = destination.with_suffix(".whole.raw"), destination.with_suffix(".raw")
        ffmpeg.run(
            [*clip, "-filter_complex", f"{track}[out]", "-map", "[out]", *RAW, str(whole)],
            cancelled=cancelled,
        )
        splice.splice(whole, tight, timeline, SAMPLE_RATE)
        whole.unlink()
        clip, track = [*RAW, "-i", str(tight)], "[0:a]anull"
    if spoken:
        # The clip gets the loudness of the voice first, or one would drown out the other.
        own = destination.with_suffix(".clip.wav")
        level(clip, track, own, target_lufs=target_lufs, cancelled=cancelled)
        both = destination.with_suffix(".voice.raw")
        _add_voice(own, both, spoken, timeline.intro_s, target_lufs)
        own.unlink()
        clip, track = [*RAW, "-i", str(both)], "[0:a]anull"
    return level(clip, track, destination, target_lufs=target_lufs, cancelled=cancelled)


def _add_voice(
    clip: Path, destination: Path, spoken: Sequence[Spoken], intro_s: float, target_lufs: float
) -> None:
    # Recordings are kept at one loudness, whatever the settings say.
    gain = 10 ** ((target_lufs - VOICE_LUFS) / 20)
    with contextlib.ExitStack() as opened, destination.open("wb") as output:
        voices = [(opened.enter_context(_Wav(item.sound, gain)), item.start_s) for item in spoken]
        own = opened.enter_context(_Wav(clip))
        for piece in voice.mix(own, voices, intro_s, SAMPLE_RATE):
            output.write(piece.tobytes())


class _Wav:
    """The samples of a stereo file that :func:`level` wrote, read as they are needed."""

    def __init__(self, file: Path, gain: float = 1.0) -> None:
        self._sound = wave.open(str(file))  # noqa: SIM115 - closed on leaving
        self._gain = gain

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._sound.close()

    def __len__(self) -> int:
        return self._sound.getnframes()

    def __getitem__(self, part: slice, /) -> np.ndarray:
        self._sound.setpos(part.start)
        samples = np.frombuffer(self._sound.readframes(part.stop - part.start), dtype="<i2")
        return samples.reshape(-1, CHANNELS).astype(np.float32) / 32768 * self._gain


def level(
    source: list[str],
    track: str,
    destination: Path,
    *,
    target_lufs: float,
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Write sound to a WAV file at one loudness.

    ``source`` are the arguments of the input, ``track`` is the filter for its sound.
    """
    wav = ["-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le"]

    target = f"I={target_lufs}:TP={TRUE_PEAK_DB}"
    before = _measure(
        [*source, "-filter_complex", f"{track},loudnorm={target}:print_format=json[out]"],
        ["-map", "[out]", "-f", "null", "-"],
        cancelled,
    )
    loudness = before["input_i"]
    if not math.isfinite(loudness) or loudness < SILENT_BELOW_LUFS:
        ffmpeg.run(
            [*source, "-filter_complex", f"{track}[out]", "-map", "[out]", *wav, str(destination)],
            cancelled=cancelled,
        )
        return destination

    spread = min(MAX_LOUDNESS_RANGE, max(LOUDNESS_RANGE, before["input_lra"]))
    correction = (
        f"loudnorm={target}:LRA={spread}:linear=true:print_format=json"
        f":measured_I={loudness}:measured_TP={before['input_tp']}"
        f":measured_LRA={before['input_lra']}:measured_thresh={before['input_thresh']}"
        f":offset={before['target_offset']}"
    )
    after = _measure(
        [*source, "-filter_complex", f"{track},{correction}[out]"],
        ["-map", "[out]", *wav, str(destination)],
        cancelled,
    )
    remaining = target_lufs - after["output_i"]
    if abs(remaining) > TOLERANCE_LU:
        log.info("Loudness is still %.1f LU off; correcting the volume.", remaining)
        uncorrected = destination.replace(destination.with_suffix(".first.wav"))
        limit = 10 ** (TRUE_PEAK_DB / 20)
        ffmpeg.run(
            [
                *("-i", str(uncorrected)),
                *("-af", f"volume={remaining:.2f}dB,alimiter=limit={limit:.3f}:level=false"),
                *wav,
                str(destination),
            ],
            cancelled=cancelled,
        )
    return destination


def _measure(
    source: list[str], output: list[str], cancelled: Callable[[], bool] | None
) -> dict[str, float]:
    """Run ffmpeg with ``loudnorm`` in JSON mode and return what it measured."""
    text = ffmpeg.run([*source, *output], cancelled=cancelled, log_level="info")
    values = json.loads(text[text.rindex("{") : text.rindex("}") + 1])
    return {name: float(value) for name, value in values.items() if name != "normalization_type"}
