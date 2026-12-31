"""Bring the sound of a clip to one loudness.

-14 LUFS is what the platforms play at, so a clip that already has it is left alone by
them. Measuring first and then correcting changes the volume without pumping, which a
single pass of ``loudnorm`` does audibly.
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Callable
from pathlib import Path

from . import ffmpeg, splice
from .timeline import Timeline

log = logging.getLogger(__name__)

SAMPLE_RATE = 48_000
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
        raw = ["-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", str(splice.CHANNELS)]
        whole, tight = destination.with_suffix(".whole.raw"), destination.with_suffix(".raw")
        ffmpeg.run(
            [*clip, "-filter_complex", f"{track}[out]", "-map", "[out]", *raw, str(whole)],
            cancelled=cancelled,
        )
        splice.splice(whole, tight, timeline, SAMPLE_RATE)
        whole.unlink()
        clip, track = [*raw, "-i", str(tight)], "[0:a]anull"
    wav = ["-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le"]

    target = f"I={target_lufs}:TP={TRUE_PEAK_DB}"
    before = _measure(
        [*clip, "-filter_complex", f"{track},loudnorm={target}:print_format=json[out]"],
        ["-map", "[out]", "-f", "null", "-"],
        cancelled,
    )
    loudness = before["input_i"]
    if not math.isfinite(loudness) or loudness < SILENT_BELOW_LUFS:
        ffmpeg.run(
            [*clip, "-filter_complex", f"{track}[out]", "-map", "[out]", *wav, str(destination)],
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
        [*clip, "-filter_complex", f"{track},{correction}[out]"],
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
