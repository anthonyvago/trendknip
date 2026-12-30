"""Runs yt-dlp in a process of its own.

A separate process can be stopped halfway, and a crash in it leaves the app
alone. This file is started by path in Python's isolated mode, so it may only use
the standard library and yt-dlp, never the rest of TrendKnip.

It reads one JSON request from stdin and writes JSON lines to stdout:
``{"event": "progress", "fraction": 0.4}``, then ``{"event": "done", ...}`` or
``{"event": "error", "code": ..., "message": ...}``.

yt-dlp by itself tries several YouTube players and confirms warnings on behalf of
the user. SPECIFICATION.md, 7.2, allows one attempt and no detours, so
:func:`one_attempt` changes that. A version of yt-dlp where this no longer works
fails the self-test and is not used.
"""

from __future__ import annotations

import errno
import io
import json
import os
import re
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

PROGRESS_INTERVAL_S = 0.25

#: What yt-dlp sends to confirm an age or a content warning. Only a user may do that.
CONFIRMATIONS = ("bpctr", "has_verified", "contentCheckOk", "racyCheckOk")

#: First match wins, so specific reasons come before "unavailable" and "sign in".
REASONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("disk_full", ("no space left on device", "not enough space on the disk")),
    ("download_failed", ("requested format is not available",)),
    ("video_private", ("private video", "video is private")),
    ("video_paid", ("premium members", "requires payment")),
    ("video_members_only", ("members-only", "members only", "this channel's members")),
    ("video_drm", ("drm protected",)),
    ("video_age_restricted", ("confirm your age", "age-restricted", "inappropriate for some")),
    (
        "video_content_warning",
        ("viewer discretion", "inappropriate or offensive", "self-harm"),
    ),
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
            "not available on this app",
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
            "removed",
            "terminated",
            "deleted",
        ),
    ),
)

#: Meaning of ``playabilityStatus.status`` when the text next to it says nothing known.
STATUSES = {
    "AGE_CHECK_REQUIRED": "video_age_restricted",
    "AGE_VERIFICATION_REQUIRED": "video_age_restricted",
    "CONTENT_CHECK_REQUIRED": "video_content_warning",
    "LIVE_STREAM_OFFLINE": "video_is_live",
    "ERROR": "video_unavailable",
    "UNPLAYABLE": "video_unavailable",
}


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
        "extractor_args": {"youtube": {"player_client": one_client(), "fetch_pot": ["never"]}},
        # yt-dlp pretends to be in another country unless told not to.
        "geo_bypass": False,
        "retries": 0,
        "extractor_retries": 0,
        "fragment_retries": 0,
        "skip_unavailable_fragments": False,
        "socket_timeout": 30,
        "format": "bv*+ba/b",
        # "res" is the short side, so this means 1080p for upright videos too. Every
        # WebView and FFmpeg build can play H.264 with AAC.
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
    return classify_text(str(error)) or "download_failed"


def classify_text(text: str) -> str | None:
    # yt-dlp starts with "[youtube] <id>: ", and an id can contain any word.
    text = re.sub(r"\[[\w:]+\] \S+: ", "", text).lower().replace("\u2019", "'")
    return next(
        (code for code, phrases in REASONS if any(phrase in text for phrase in phrases)), None
    )


# --------------------------------------------------------------------------
# One attempt
# --------------------------------------------------------------------------


def one_client() -> list[str]:
    """Ask YouTube as one kind of player, and rule out every other one.

    The first of yt-dlp's own choices is the one its makers expect most of. Players
    that need a login are of no use here.
    """
    from yt_dlp.extractor.youtube import YoutubeIE
    from yt_dlp.extractor.youtube._base import INNERTUBE_CLIENTS

    chosen = next(
        name
        for name in YoutubeIE._DEFAULT_CLIENTS
        if not INNERTUBE_CLIENTS[name].get("REQUIRE_AUTH")
    )
    return [chosen, *(f"-{name}" for name in INNERTUBE_CLIENTS if name != chosen)]


def refusal(answer: Any) -> Stop | None:
    """The reason in an answer of YouTube not to play the video, if there is one."""
    playability = (answer or {}).get("playabilityStatus") or {}
    status = playability.get("status")
    if status in (None, "OK"):
        return None
    message = (playability.get("errorScreen") or {}).get("playerErrorMessageRenderer") or {}
    text = " ".join(
        [playability.get("reason") or "", *(playability.get("messages") or [])]
        + [_plain(message.get(name)) for name in ("reason", "subreason")]
    )
    code = classify_text(text) or STATUSES.get(status, "youtube_refused")
    return Stop(code, f"{status}: {text}")


def _plain(text: Any) -> str:
    text = text or {}
    return text.get("simpleText") or "".join(run.get("text", "") for run in text.get("runs") or [])


def one_attempt() -> Any:
    """The YouTube extractor of yt-dlp, without its detours.

    It stops at the first refusal and leaves out every confirmation the user did not
    give, including the one for cookies.
    """
    from yt_dlp.extractor.youtube import YoutubeIE as Original
    from yt_dlp.utils import ExtractorError

    # yt-dlp derives the name of an extractor from the name of its class.
    class YoutubeIE(Original):
        def _download_webpage_with_retries(self, *args, query=None, **kwargs):
            query = {key: value for key, value in (query or {}).items() if key not in CONFIRMATIONS}
            kwargs["retry_fatal"] = True
            try:
                return super()._download_webpage_with_retries(*args, query=query, **kwargs)
            except ExtractorError as error:
                if (code := classify(error)) == "youtube_refused":
                    raise Stop(code, str(error)) from error
                return None  # Without this page yt-dlp can still ask the player.

        @staticmethod
        def _get_checkok_params():
            return {}

        def _initialize_consent(self):
            pass

        def _download_initial_webpage(self, webpage_url, webpage_client, video_id):
            page = super()._download_initial_webpage(webpage_url, webpage_client, video_id)
            answer = page and self._search_json(
                self._YT_INITIAL_PLAYER_RESPONSE_RE, page, "player response", video_id, fatal=False
            )
            if stop := refusal(answer):
                raise stop
            return page

        def _extract_player_response(self, client, video_id, *args, **kwargs):
            try:
                answer = super()._extract_player_response(client, video_id, *args, **kwargs)
            except ExtractorError as error:
                raise Stop(classify(error), str(error)) from error
            if stop := refusal(answer):
                raise stop
            return answer

    for name in vars(YoutubeIE):
        if not name.startswith("__") and not hasattr(Original, name):
            raise RuntimeError(f"This version of yt-dlp has no {name}.")
    return YoutubeIE()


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
        ydl.add_info_extractor(one_attempt())
        info = ydl.extract_info(request["url"], download=False)
        if not info:
            raise Stop("video_unavailable", "YouTube gave no details.")
        progress.total = check(info, request)
        # The same way yt-dlp continues from saved details, so YouTube is asked once.
        ydl.process_ie_result(ydl.sanitize_info(info, True), download=True)
    emit(event="done")


def self_test(request: dict[str, Any], emit: Callable[..., None]) -> None:
    """Prove that this copy of yt-dlp loads, works, and stops at a refusal."""
    import yt_dlp
    import yt_dlp_ejs

    for module in (yt_dlp, yt_dlp_ejs):
        if not Path(str(module.__file__)).is_relative_to(request["library"]):
            raise RuntimeError(f"{module.__name__} was loaded from the wrong folder.")

    refused = {"status": "LOGIN_REQUIRED", "reason": "Sign in to confirm you're not a bot"}
    playable = {"status": "OK"}
    for page, player, outcome, questions in (
        (refused, playable, "youtube_refused", 0),
        (playable, refused, "youtube_refused", 1),
        (playable, playable, None, 1),
    ):
        rehearsal = Rehearsal(page, player)
        if (rehearsal.run(request), len(rehearsal.asked)) != (outcome, questions):
            raise RuntimeError("This version of yt-dlp does not stop at the first refusal.")
        if rehearsal.confirmed:
            raise RuntimeError("This version of yt-dlp confirms warnings by itself.")
    emit(event="done", version=yt_dlp.version.__version__, ejs=yt_dlp_ejs.version)


class Rehearsal:
    """Looks up a video while this class plays YouTube, without any network."""

    VIDEO_ID = "rehearsal-1"

    def __init__(self, page: dict[str, Any], player: dict[str, Any]) -> None:
        self._page = page
        self._player = player
        #: The kinds of player that asked for the video, in order.
        self.asked: list[str] = []
        self.confirmed = False

    def run(self, request: dict[str, Any]) -> str | None:
        """The code of the refusal, or None when the video could be downloaded."""
        from yt_dlp import YoutubeDL

        with YoutubeDL(options(request, lambda _: None)) as ydl:
            ydl.add_info_extractor(one_attempt())
            ydl.urlopen = self._answer
            try:
                ydl.extract_info(f"https://www.youtube.com/watch?v={self.VIDEO_ID}", download=False)
            except Exception as error:
                return classify(error)
            finally:
                self.confirmed |= any(cookie.name == "SOCS" for cookie in ydl.cookiejar)
        return None

    def _answer(self, request: Any) -> Any:
        from yt_dlp.networking.common import Response

        url = getattr(request, "url", request)
        sent = (getattr(request, "data", None) or b"").decode()
        self.confirmed |= any(word in url + sent for word in CONFIRMATIONS)

        body, kind = "{}", "application/json"
        if "/youtubei/v1/player" in url:
            self.asked.append(json.loads(sent)["context"]["client"]["clientName"])
            body = json.dumps(self._details(self._player))
        elif "/watch" in url:
            details = json.dumps(self._details(self._page))
            body = f"<script>var ytInitialPlayerResponse = {details};</script>"
            kind = "text/html"
        return Response(io.BytesIO(body.encode()), url=url, headers={"Content-Type": kind})

    def _details(self, playability: dict[str, Any]) -> dict[str, Any]:
        file = {"itag": 18, "url": "https://rehearsal.googlevideo.com/videoplayback?itag=18"}
        file |= {"mimeType": 'video/mp4; codecs="avc1.42001E, mp4a.40.2"'}
        return {
            "playabilityStatus": playability,
            "videoDetails": {"videoId": self.VIDEO_ID, "title": "Test", "lengthSeconds": "60"},
            "streamingData": {"formats": [file | {"width": 640, "height": 360}]},
        }


def _end_children_with_us() -> None:
    """Let Windows end FFmpeg and Deno when this process ends, even by a crash.

    Elsewhere the app ends the process group, which outlives its first process.
    """
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", ctypes.c_ulonglong * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kill_on_job_close, extended_limit_information = 0x2000, 9
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    # The handle stays open on purpose: Windows closes it when this process ends.
    job = wintypes.HANDLE(kernel32.CreateJobObjectW(None, None))
    limits = ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = kill_on_job_close
    kernel32.SetInformationJobObject(
        job, extended_limit_information, ctypes.byref(limits), ctypes.sizeof(limits)
    )
    kernel32.AssignProcessToJobObject(job, wintypes.HANDLE(kernel32.GetCurrentProcess()))


def _stop_when_parent_closes() -> None:
    """The app keeps stdin open. When it is gone, take FFmpeg and Deno along."""
    while os.read(0, 1024):
        pass
    if sys.platform != "win32" and os.getpgrp() == os.getpid():
        os.killpg(os.getpgrp(), signal.SIGKILL)
    os._exit(1)


def main() -> None:
    _end_children_with_us()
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
