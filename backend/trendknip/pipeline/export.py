"""Render one clip: crop path, captions, and sound to an MP4.

The picture is one ffmpeg pass over a continuous piece of the source. Everything is
made in a work folder and only moved to the user's folder when it is complete, so a
failed or cancelled export never leaves a broken file behind.
"""

from __future__ import annotations

import errno
import logging
import shutil
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

from .. import disk, files
from ..config import ExportSettings
from ..errors import Space, describe, is_disk_full
from . import branding, captions, colour, encoders, ffmpeg, filenames, loudness
from .captions import CaptionStyle
from .encoders import Encoder
from .framing import RATIOS
from .reframe.croppath import CropPath, fit_expression, position_expression, step_expression
from .timeline import Timeline
from .transcript import Word
from .voice import Spoken, with_voice

log = logging.getLogger(__name__)

#: Behind the captions of a source without a picture.
PLAIN_BACKGROUND = "0x14161A"

AUDIO_BITRATE = "192k"

#: Frame rates players expect. A source in between, such as a phone recording with a
#: variable rate, gets the nearest one.
FRAME_RATES = {
    24000 / 1001: "24000/1001",
    24: "24",
    25: "25",
    30000 / 1001: "30000/1001",
    30: "30",
    50: "50",
    60000 / 1001: "60000/1001",
    60: "60",
}

#: Free space to insist on, per second of clip: the highest bit rate of the picture, the
#: sound, and the uncompressed sound in the work folder.
BYTES_PER_SECOND = encoders.MAX_BITS_PER_SECOND // 8 + 1_100_000

#: How much finer than the frame rate the picture is cut.
FINER = 4

#: Share of the progress bar for the sound, which goes first.
AUDIO_SHARE = 0.05


class ExportError(RuntimeError):
    """An export failed. ``code`` is one of the export error codes in docs/API.md.

    The message ends up in the log, so it must not name the clip or the folder.
    """

    def __init__(self, code: str, message: str, space: Space | None = None) -> None:
        super().__init__(message)
        self.code = code
        #: Only with ``disk_full``.
        self.space = space


@dataclass
class ExportRequest:
    source: Path
    directory: Path
    #: File name without extension. Made safe and unique when the file is placed.
    name: str
    #: Which part of the source, without the pauses that are cut out.
    timeline: Timeline
    #: Counts the time of the source from the start of the clip, cuts included. Without
    #: segments the clip gets a plain background.
    crop_path: CropPath
    words: list[Word]
    style: CaptionStyle
    ratio: str = "9:16"
    caption_position: float | None = None
    branding: branding.Branding = branding.Branding()
    #: The user's own voice, at its place in the clip.
    spoken: Sequence[Spoken] = ()

    @property
    def duration_s(self) -> float:
        return self.timeline.duration_s

    @property
    def captions(self) -> list[Word]:
        """The words in the time of the clip, with those of the user's own voice."""
        to_clip = self.timeline.to_clip
        words = [replace(w, start=to_clip(w.start), end=to_clip(w.end)) for w in self.words]
        return with_voice(words, self.spoken)


# --------------------------------------------------------------------------
# Filtergraph
# --------------------------------------------------------------------------


def build_video_graph(
    request: ExportRequest,
    *,
    frame_rate: str,
    colours: str,
    subtitles: str | None,
    fonts: str,
    brand: str = "",
) -> str:
    """The filtergraph for the picture. ``subtitles`` and ``fonts`` are bare names.

    ``brand`` comes from :func:`branding.filters`.
    """
    width, height = RATIOS[request.ratio]
    path = request.crop_path
    fits = [segment.fit for segment in path.segments]
    # The size as displayed: this undoes non-square pixels.
    source = f"[{ffmpeg.MAIN_PICTURE}]scale={path.source_width}:{path.source_height},setsar=1"

    if not fits:
        size = f"{width}x{height}"
        parts = [f"color=c={PLAIN_BACKGROUND}:s={size}:r={frame_rate},format=yuv420p[scene]"]
    elif all(fits):
        parts = [f"{source}[whole]", *_fit("whole", width, height, colours, "scene")]
    elif not any(fits):
        parts = [f"{source},{_crop(path, width, height)},{colours}[scene]"]
    else:
        parts = [
            f"{source},split[left][right]",
            f"[left]{_crop(path, width, height)},{colours}[cropped]",
            *_fit("right", width, height, colours, "fitted"),
            f"[cropped][fitted]overlay=enable='{fit_expression(path)}'[scene]",
        ]

    # Only now a constant frame rate: the crop needs the timestamps of the source. The
    # last frame is held in case the picture stops before the sound, and the first one
    # stays on screen during an introduction.
    tighten = f"{_without_cuts(request.timeline, frame_rate)}," if request.timeline.cuts else ""
    hold = f"start={round(request.timeline.intro_s * Fraction(frame_rate))}:start_mode=clone"
    steady = f"fps={frame_rate}:start_time=0,tpad={hold}:stop=-1:stop_mode=clone,setsar=1"
    final = f"[scene]{tighten}{steady}{brand}"
    if subtitles:
        final += f",ass=filename={subtitles}:fontsdir={fonts}"
    return ";\n".join([*parts, f"{final}[vout]"])


def _without_cuts(timeline: Timeline, frame_rate: str) -> str:
    """Drop the frames in the cuts and close the gaps.

    After the crop, which keeps following the time of the source: at a join the window
    is where it belongs for the next frame, without a pan.
    """
    kept: list[tuple[float, float]] = [(0.0, 1.0)]
    removed: list[tuple[float, float]] = [(0.0, 0.0)]
    total = 0.0
    for cut in timeline.cuts:
        total += cut.duration_s
        end_s = cut.end_s - timeline.start_s
        kept += [(cut.start_s - timeline.start_s, 0.0), (end_s, 1.0)]
        removed.append((end_s, total))
    return (
        # More frames than needed, by repeating them. Otherwise a join is up to a frame
        # off, or shows the last frame before the cut when the source has few frames.
        f"fps={FINER}*{frame_rate}:start_time=0,select='{step_expression(kept)}',"
        f"setpts='(T-{step_expression(removed, variable='T')})/TB'"
    )


def _crop(path: CropPath, width: int, height: int) -> str:
    window = next(segment for segment in path.segments if not segment.fit)
    if all(segment.is_static for segment in path.segments):
        x, y = position_expression(path, "x"), position_expression(path, "y")
        crop = f"crop={window.width}:{window.height}:x='{x}':y='{y}'"
        return f"{crop},scale={width}:{height}:flags=lanczos"

    # Scale first: the window moves in whole pixels, and those steps are smaller, so
    # smoother, in the enlarged picture.
    zoom = max(width / window.width, height / window.height)
    whole = f"{_even(path.source_width * zoom)}:{_even(path.source_height * zoom)}"
    x = position_expression(path, "x", scale=zoom)
    y = position_expression(path, "y", scale=zoom)
    return f"scale={whole}:flags=lanczos,crop={width}:{height}:x='{x}':y='{y}'"


def _even(value: float) -> int:
    """Round up to an even number, which 4:2:0 video needs."""
    return -(-int(value + 0.999) // 2) * 2


def _fit(source: str, width: int, height: int, colours: str, result: str) -> list[str]:
    """The whole picture over a blurred, enlarged copy of itself."""
    return [
        f"[{source}]scale={width}:{height}:force_original_aspect_ratio=decrease"
        f":force_divisible_by=2:flags=lanczos,{colours},split[front][back]",
        # Blurring a quarter of the size looks the same and is much faster.
        f"[back]scale={width // 4}:{height // 4}:force_original_aspect_ratio=increase"
        f":force_divisible_by=2,crop={width // 4}:{height // 4},gblur=sigma=8,"
        f"scale={width}:{height}:flags=bicubic,setsar=1[blurred]",
        f"[blurred][front]overlay=(W-w)/2:(H-h)/2[{result}]",
    ]


def nearest_frame_rate(fps: float | None) -> str:
    if not fps or fps < 23:
        return "30"  # captions would change visibly late at the rate of the source
    return FRAME_RATES[min(FRAME_RATES, key=lambda rate: abs(rate - fps))]


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def export_clip(
    request: ExportRequest,
    *,
    work_dir: Path,
    settings: ExportSettings,
    on_progress: Callable[[float], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Render one clip and return the path of the finished file.

    ``work_dir`` belongs to this export alone; the caller removes it. Raises
    :class:`ExportError`, or :class:`ffmpeg.Cancelled`.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    _prepare_directory(request.directory)
    try:
        needed = expected_bytes(request.duration_s)
        with disk.promise(work_dir, needed) as room:
            # After the promise, so a download that starts now counts with this export.
            _check_space(request, work_dir, room)

            def report(fraction: float) -> None:
                room.left = int(needed * (1 - fraction))
                if on_progress:
                    on_progress(fraction)

            video = _render(request, work_dir, settings, report, cancelled)
        subtitles = None
        if settings.write_srt and request.captions:
            subtitles = captions.write_srt(work_dir / "clip.srt", request.captions)
        return _place(video, subtitles, request)
    except ffmpeg.FFmpegError as exc:
        if exc.disk_full:
            raise ExportError("disk_full", str(exc), _tightest(request, work_dir)) from exc
        raise ExportError("export_failed", str(exc)) from exc
    except OSError as exc:
        if is_disk_full(exc):
            raise ExportError("disk_full", describe(exc), _tightest(request, work_dir)) from exc
        raise ExportError("folder_unavailable", describe(exc)) from exc


def _prepare_directory(directory: Path) -> None:
    if not directory.is_absolute():
        raise ExportError("folder_unavailable", "The export folder must be a full path.")
    try:
        # Not the parents: a missing one means a disconnected drive, and creating it
        # would hide the clip in a place nobody looks.
        directory.mkdir(exist_ok=True)
        # Find out now that it is read-only, not after rendering.
        tempfile.TemporaryFile(dir=directory).close()
    except OSError as exc:
        raise ExportError(
            "folder_unavailable", f"Cannot use the export folder ({describe(exc)})."
        ) from exc


def expected_bytes(duration_s: float) -> int:
    return round(duration_s * BYTES_PER_SECOND)


def _check_space(request: ExportRequest, work_dir: Path, room: disk.Promise) -> None:
    space = _tightest(request, work_dir, room)
    if space.free_bytes < space.needed_bytes:
        raise ExportError("disk_full", "There is not enough free disk space for this clip.", space)


def _tightest(request: ExportRequest, work_dir: Path, room: disk.Promise | None = None) -> Space:
    """The numbers of the drive with the least room: that of the work or of the result."""
    size = expected_bytes(request.duration_s)
    places = (work_dir, request.directory)
    return min(
        (disk.space_for(place, size, before=room) for place in places),
        key=lambda space: space.free_bytes,
    )


def _render(
    request: ExportRequest,
    work_dir: Path,
    settings: ExportSettings,
    on_progress: Callable[[float], None] | None,
    cancelled: Callable[[], bool] | None,
) -> Path:
    width, height = RATIOS[request.ratio]
    info = ffmpeg.probe(request.source)

    sound = loudness.normalise(
        request.source,
        work_dir / "sound.wav",
        audio_index=info.audio_index,
        timeline=request.timeline,
        target_lufs=settings.loudness_lufs,
        spoken=request.spoken,
        cancelled=cancelled,
    )

    subtitles = None
    if request.captions:
        subtitles = captions.write_ass(
            work_dir / "captions.ass",
            request.captions,
            request.style,
            width=width,
            height=height,
            position=request.caption_position,
        ).name
    fonts = captions.stage_fonts(work_dir)
    brand = branding.filters(
        request.branding,
        request.captions,
        request.style,
        frame=(width, height),
        position=request.caption_position,
        work_dir=work_dir,
        fonts=fonts,
    )
    graph = build_video_graph(
        request,
        frame_rate=nearest_frame_rate(info.fps),
        colours=colour.normalise(info),
        subtitles=subtitles,
        fonts=fonts,
        brand=brand,
    )

    def video_progress(fraction: float) -> None:
        if on_progress:
            on_progress(AUDIO_SHARE + (1 - AUDIO_SHARE) * fraction)

    result = work_dir / "clip.mp4"

    def encode(encoder: Encoder) -> None:
        timeline = request.timeline
        start, source_length = f"{timeline.start_s:.4f}", timeline.end_s - timeline.start_s
        length = f"{request.duration_s:.4f}"
        ffmpeg.run(
            [
                *("-ss", start, "-t", f"{source_length:.4f}", "-i", str(request.source)),
                *("-i", str(sound)),
                *ffmpeg.graph_args(graph, work_dir / "graph.txt"),
                *("-map", "[vout]", "-map", "1:a", "-t", length),
                *encoder.args(settings.crf),
                *colour.OUTPUT_ARGS,
                *("-c:a", "aac", "-b:a", AUDIO_BITRATE),
                # The source can hold a location or a device name.
                *("-map_metadata", "-1", "-map_chapters", "-1"),
                *("-movflags", "+faststart", str(result)),
            ],
            total_duration_s=request.duration_s,
            on_progress=video_progress,
            cancelled=cancelled,
            cwd=work_dir,
        )

    hardware = encoders.hardware_encoder() if settings.prefer_hardware_encoder else None
    if hardware is None:
        encode(encoders.SOFTWARE)
        return result
    try:
        encode(hardware)
    except ffmpeg.FFmpegError as exc:
        if exc.disk_full:
            raise
        log.warning("%s failed during an export; using libx264 instead.", hardware.name)
        encode(encoders.SOFTWARE)
    return result


def _place(video: Path, subtitles: Path | None, request: ExportRequest) -> Path:
    """Move the finished files to the user's folder, never over an existing file."""
    suffixes = (".mp4", ".srt") if subtitles else (".mp4",)
    destination = filenames.free_path(request.directory, request.name, suffixes)
    if subtitles:
        _move(subtitles, destination.with_suffix(".srt"))
    try:
        _move(video, destination)
    except OSError:
        if subtitles:
            destination.with_suffix(".srt").unlink(missing_ok=True)
        raise
    return destination


def _move(source: Path, destination: Path) -> None:
    """Move a file so that ``destination`` is either complete or absent."""
    try:
        files.replace(source, destination)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    # Another drive. Copy under a temporary name first.
    partial = destination.with_name(f".{destination.stem[:40]}.part")
    try:
        shutil.copyfile(source, partial)
        files.replace(partial, destination)
    finally:
        partial.unlink(missing_ok=True)
