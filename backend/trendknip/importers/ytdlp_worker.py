"""Runs yt-dlp in a process of its own.

A separate process can be stopped halfway, and a crash in it leaves the app
alone. This file is started by path in Python's isolated mode, so it may only use
the standard library and yt-dlp, never the rest of TrendKnip.

It reads one JSON request from stdin and writes JSON lines to stdout:
``{"event": "progress", "fraction": 0.4}``, then ``{"event": "done", ...}`` or
``{"event": "error", "code": ..., "message": ...}``.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import signal
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

OUTPUT_NAME = "source"

#: Single YouTube videos only. Playlists and channels are other extractors.
EXTRACTORS = ["youtube"]

#: yt-dlp adds these player clients by itself when YouTube asks to sign in or to
#: confirm an age. That works around a refusal, so they are excluded (7.2).
FALLBACK_CLIENTS = ("web_embedded", "web_creator", "ios_producer", "android", "mweb")

PROGRESS_INTERVAL_S = 0.25

#: First match wins, so specific reasons come before "unavailable" and "sign in".
REASONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("disk_full", ("no space left on device", "not enough space on the disk")),
    ("download_failed", ("requested format is not available",)),
    ("video_private", ("private video", "video is private")),
    ("video_members_only", ("members-only", "members only", "this channel's members")),
    ("video_drm", ("drm",)),
    ("video_age_restricted", ("confirm your age", "age-restricted", "inappropriate for some")),
    (
        "video_is_live",
        ("live event will begin", "live event has ended", "premieres in", "premiere will begin"),
    ),
    (
        "youtube_refused",
        (
            "not a bot",
            "sign in",
            "captcha",
            "rate-limited",
            "try again later",
            "your ip is likely being blocked",
            "http error 403",
            "http error 429",
        ),
    ),
    (
        "video_unavailable",
        (
            "unavailable",
            "not available",
            "isn't available",
            "in your country",
            "requires payment",
            "removed",
            "terminated",
            "deleted",
        ),
    ),
)


class Stop(Exception):
    """The download may not continue. ``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def options(request: dict[str, Any], on_progress: Callable[[dict[str, Any]], None]) -> dict:
    """The complete configuration of yt-dlp. It reads no configuration files itself.

    One attempt, as an anonymous visitor. Nothing may be added here that gets
    around a refusal by YouTube (SPECIFICATION.md, 7.2); a test guards this list.
    """
    return {
        "quiet": True,
        "noprogress": True,
        "logger": _Silent(),
        "allowed_extractors": EXTRACTORS,
        "noplaylist": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["default", *(f"-{name}" for name in FALLBACK_CLIENTS)],
                "fetch_pot": ["never"],
            }
        },
        # yt-dlp pretends to be in another country unless told not to.
        "geo_bypass": False,
        "retries": 0,
        "extractor_retries": 0,
        "fragment_retries": 0,
        "skip_unavailable_fragments": False,
        "socket_timeout": 30,
        "format": "bv*[height<=?1080]+ba/b[height<=?1080]",
        # Every WebView and FFmpeg build can play H.264 with AAC.
        "format_sort": ["res:1080", "vcodec:h264", "acodec:aac"],
        "merge_output_format": "mp4",
        "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
        "ffmpeg_location": request["ffmpeg_dir"],
        "js_runtimes": {"deno": {"path": request["deno"]}},
        "remote_components": [],
        "cachedir": False,
        "paths": {"home": request["folder"]},
        "outtmpl": {"default": f"{OUTPUT_NAME}.%(ext)s"},
        "updatetime": False,
        "progress_hooks": [on_progress],
    }


class _Silent:
    """yt-dlp would otherwise print titles and advice that does not apply here."""

    def debug(self, message: str) -> None: ...

    def warning(self, message: str) -> None: ...

    def error(self, message: str) -> None: ...


def classify(error: BaseException) -> str:
    """Turn an exception of yt-dlp into one of the codes in docs/API.md."""
    if isinstance(error, Stop):
        return error.code
    inner = (getattr(error, "exc_info", None) or (None, None))[1]
    if any(getattr(item, "errno", None) == errno.ENOSPC for item in (error, inner)):
        return "disk_full"
    text = str(error).lower().replace("\u2019", "'")
    return next(
        (code for code, phrases in REASONS if any(phrase in text for phrase in phrases)),
        "download_failed",
    )


def expected_bytes(info: dict[str, Any]) -> int:
    """Size of the chosen formats together. 0 when YouTube does not say."""
    duration = info.get("duration") or 0
    total = 0.0
    for item in info.get("requested_formats") or [info]:
        size = item.get("filesize") or item.get("filesize_approx")
        total += size or (item.get("tbr") or 0) * 1000 / 8 * duration
    return int(total)


def check(info: dict[str, Any], request: dict[str, Any]) -> int:
    """Look at the details before any media is downloaded. Returns the expected size."""
    if info.get("_type", "video") != "video" or info.get("id") != request["video_id"]:
        raise Stop("video_unavailable", "YouTube answered with something else than this video.")
    if info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
        raise Stop("video_is_live", "The video is live or still has to start.")

    size = expected_bytes(info)
    if not request["confirmed_large"] and (
        size > request["large_bytes"] or (info.get("duration") or 0) > request["large_duration_s"]
    ):
        raise Stop("confirm_large", "The video is larger than expected.")
    # Picture and sound arrive as two files and exist twice while they are merged.
    if shutil.disk_usage(request["folder"]).free < 2 * size:
        raise Stop("disk_full", "Not enough free disk space.")
    return size


class Progress:
    """Adds up the separate files of one download."""

    def __init__(self, emit: Callable[..., None]) -> None:
        self.total = 0
        self._emit = emit
        self._finished = 0
        self._last = 0.0

    def __call__(self, status: dict[str, Any]) -> None:
        done = status.get("downloaded_bytes") or 0
        total = self.total or status.get("total_bytes") or status.get("total_bytes_estimate")
        finished = status["status"] == "finished"
        if total and (finished or time.monotonic() - self._last > PROGRESS_INTERVAL_S):
            self._last = time.monotonic()
            self._emit(event="progress", fraction=min(1.0, (self._finished + done) / total))
        if finished:
            self._finished += done


def download(request: dict[str, Any], emit: Callable[..., None]) -> None:
    from yt_dlp import YoutubeDL

    progress = Progress(emit)
    with YoutubeDL(options(request, progress)) as ydl:
        info = ydl.extract_info(request["url"], download=False)
        if not info:
            raise Stop("video_unavailable", "YouTube gave no details.")
        progress.total = check(info, request)
        # The same way yt-dlp continues from saved details, so YouTube is asked once.
        ydl.process_ie_result(ydl.sanitize_info(info, True), download=True)
    emit(event="done")


def self_test(request: dict[str, Any], emit: Callable[..., None]) -> None:
    """Prove that this copy of yt-dlp loads and accepts our configuration."""
    import yt_dlp
    import yt_dlp_ejs

    for module in (yt_dlp, yt_dlp_ejs):
        if not Path(str(module.__file__)).is_relative_to(request["library"]):
            raise RuntimeError(f"{module.__name__} was loaded from the wrong folder.")
    with yt_dlp.YoutubeDL(options(request, lambda _: None)) as ydl:
        ydl.get_info_extractor("Youtube")
    emit(event="done", version=yt_dlp.version.__version__, ejs=yt_dlp_ejs.version)


def _stop_when_parent_closes() -> None:
    """The app keeps stdin open. When it is gone, take FFmpeg and Deno along."""
    while os.read(0, 1024):
        pass
    if sys.platform != "win32" and os.getpgrp() == os.getpid():
        os.killpg(os.getpgrp(), signal.SIGKILL)
    os._exit(1)  # On Windows the job object of the shell ends the children.


def main() -> None:
    request = json.loads(sys.stdin.readline())
    threading.Thread(target=_stop_when_parent_closes, daemon=True).start()

    channel = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # Whatever yt-dlp or a child prints must not end up between our lines.

    def emit(**event: Any) -> None:
        channel.write(json.dumps(event) + "\n")
        channel.flush()

    os.environ["YTDLP_NO_PLUGINS"] = "1"
    if request.get("library"):
        sys.path.insert(0, request["library"])
    try:
        {"download": download, "self_test": self_test}[request["action"]](request, emit)
    except Exception as error:
        message = f"{type(error).__name__}: {error}"
        emit(event="error", code=classify(error), message=message[:500])
        sys.exit(1)


if __name__ == "__main__":
    main()
