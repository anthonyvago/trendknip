"""A copy of the source that the player in the app can show.

WebView2 and WKWebView play H.264 with AAC everywhere. Matroska, WebM, HEVC, and
10-bit video play on some computers and not on others, so those get a copy: only the
container when that is enough, otherwise 720p H.264. Export always uses the original.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .. import paths
from ..db.models import Source
from ..files import atomic_path
from ..pipeline import ffmpeg
from ..pipeline.export import TONE_MAP

log = logging.getLogger(__name__)

PREVIEW_NAME = "preview.mp4"
THUMBNAIL_NAME = "thumbnail.jpg"

PLAYABLE_VIDEO = "h264"
PLAYABLE_PIXELS = ("yuv420p", "yuvj420p")
PLAYABLE_AUDIO = ("aac", "mp3")

#: Shortest side of the copy.
PREVIEW_SIZE = 720
THUMBNAIL_WIDTH = 480

MEDIA_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}


@dataclass
class Preview:
    #: None while the copy is being made.
    file: Path | None
    progress: float | None = None

    @property
    def media_type(self) -> str:
        # Chromium refuses video/quicktime, but plays the same file as video/mp4.
        return MEDIA_TYPES.get(self.file.suffix if self.file else "", "video/mp4")


@dataclass
class _Work:
    progress: float = 0.0
    failed: bool = False
    stop: threading.Event = field(default_factory=threading.Event)


class PreviewMaker:
    """Makes the copies in the background, one at a time."""

    def __init__(self) -> None:
        self._work: dict[str, _Work] = {}
        self._playable: dict[tuple[str, int], bool] = {}
        self._lock = threading.Lock()
        self._executor: ThreadPoolExecutor | None = None

    def start(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="preview")

    def stop(self) -> None:
        with self._lock:
            for work in self._work.values():
                work.stop.set()
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None
        self._work.clear()
        self._playable.clear()

    def discard(self, source_id: str) -> None:
        """Stop working on a source whose file is about to go."""
        with self._lock:
            work = self._work.pop(source_id, None)
        if work is not None:
            work.stop.set()

    def get(self, source: Source) -> Preview:
        """The file to play, or how far making it has come. Starts the work when needed."""
        original = Path(source.path)
        copy = original.with_name(PREVIEW_NAME)
        if copy.is_file():
            return Preview(copy)
        if self._is_playable(original):
            return Preview(original)

        with self._lock:
            work = self._work.get(source.id)
            if work is None and self._executor is not None:
                work = self._work[source.id] = _Work()
                self._executor.submit(self._make, source, copy, work)
        if work is None or work.failed:
            return Preview(original)  # it may still play here, and nothing else is left
        return Preview(None, work.progress)

    def _is_playable(self, file: Path) -> bool:
        key = (str(file), file.stat().st_mtime_ns)
        if key not in self._playable:
            self._playable[key] = is_playable(ffmpeg.probe(file))
        return self._playable[key]

    def _make(self, source: Source, copy: Path, work: _Work) -> None:
        def on_progress(fraction: float) -> None:
            work.progress = fraction

        try:
            info = ffmpeg.probe(Path(source.path))
            with atomic_path(copy) as partial:
                ffmpeg.run(
                    [*preview_args(info), str(partial)],
                    total_duration_s=info.duration_s,
                    on_progress=on_progress,
                    cancelled=work.stop.is_set,
                )
        except ffmpeg.Cancelled:
            pass
        except (ffmpeg.FFmpegError, OSError):
            log.exception("Could not make a playable copy of source %s.", source.id)
            work.failed = True
        else:
            with self._lock:
                self._work.pop(source.id, None)


def is_playable(info: ffmpeg.MediaInfo) -> bool:
    if info.audio_count > 1:
        return False  # the player might choose another track than the export
    containers = info.container.split(",")
    if not info.has_video:
        return ("mp4" in containers and info.audio_codec == "aac") or (
            info.audio_codec in ("mp3", "pcm_s16le") and containers in (["mp3"], ["wav"])
        )
    return "mp4" in containers and _plays_video(info) and _plays_audio(info)


def _plays_video(info: ffmpeg.MediaInfo) -> bool:
    return info.video_codec == PLAYABLE_VIDEO and info.pixel_format in PLAYABLE_PIXELS


def _plays_audio(info: ffmpeg.MediaInfo) -> bool:
    return not info.has_audio or info.audio_codec in PLAYABLE_AUDIO


def preview_args(info: ffmpeg.MediaInfo) -> list[str]:
    """ffmpeg arguments for the copy, without the output file."""
    args = ["-i", str(info.path), "-map", f"0:{info.audio_index}"]
    args += ["-map_metadata", "-1", "-movflags", "+faststart"]
    if info.has_video:
        args += ["-map", ffmpeg.MAIN_PICTURE, *_picture_args(info)]
    return [*args, "-c:a", *(["copy"] if _plays_audio(info) else ["aac", "-ac", "2"])]


def _picture_args(info: ffmpeg.MediaInfo) -> list[str]:
    if _plays_video(info):
        return ["-c:v", "copy"]
    size = (
        f"scale='if(gt(iw,ih),-2,min(iw,{PREVIEW_SIZE}))':'if(gt(iw,ih),min(ih,{PREVIEW_SIZE}),-2)'"
    )
    colours = TONE_MAP if info.is_hdr else "format=yuv420p"
    return [
        *("-vf", f"{size},setsar=1,{colours}"),
        *("-c:v", "libx264", "-preset", "veryfast", "-crf", "26"),
        # Frequent key frames make dragging along the timeline smooth.
        *("-force_key_frames", "expr:gte(t,n_forced*1)"),
    ]


def make_thumbnail(source: Source) -> Path | None:
    """A still from early in the video. None without a picture."""
    file = Path(source.path)
    if not source.has_video or not paths.is_inside(file, paths.media_dir()):
        return None
    target = file.with_name(THUMBNAIL_NAME)
    if target.is_file():
        return target
    if not file.is_file():
        return None
    try:
        with atomic_path(target) as partial:
            ffmpeg.run(
                [
                    *("-ss", f"{source.duration_s * 0.1:.2f}", "-i", str(file)),
                    *("-map", ffmpeg.MAIN_PICTURE),
                    *("-vf", f"scale={THUMBNAIL_WIDTH}:-2", "-frames:v", "1", "-q:v", "4"),
                    *("-update", "1", str(partial)),
                ]
            )
    except (ffmpeg.FFmpegError, OSError):
        log.warning("Could not make a thumbnail for source %s.", source.id)
        return None
    return target


#: Process-wide.
previews = PreviewMaker()
