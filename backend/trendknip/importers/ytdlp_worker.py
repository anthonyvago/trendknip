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

For a link to another website, :func:`restrict_website` does the same, and
:func:`guard_connections` keeps every connection on the public internet.
"""

from __future__ import annotations

import contextlib
import errno
import io
import ipaddress
import json
import os
import re
import shutil
import signal
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

OUTPUT_NAME = "source"

#: Single YouTube videos only. Playlists and channels are other extractors.
YOUTUBE = ["youtube"]
#: Every other website yt-dlp knows. YouTube has rules of its own, so it is only
#: reached through a link to YouTube.
WEBSITES = ["default", "-.*youtube.*"]
YOUTUBE_HOSTS = ("youtube.com", "youtube-nocookie.com", "youtu.be", "googlevideo.com")

#: What yt-dlp fetches by itself. Everything else would need another program.
PROTOCOLS = {"http", "https", "m3u8", "m3u8_native", "http_dash_segments"}

#: Extractors of yt-dlp for a page or file it does not know.
ANY_PAGE = ("Generic", "HTML5MediaEmbed")

ADULT_AGE = 18

#: Files the app can work with as they are. Anything else goes into Matroska, which
#: holds every codec, so nothing is fetched for nothing.
KEPT_AS_IS = ("mp4", "m4v", "mov", "mkv", "webm", "mp3", "m4a", "wav")
MP4 = ("mp4", "m4v", "mov")

#: Largest page, manifest, or other answer that is not the video.
MAX_ANSWER_BYTES = 20_000_000
#: A title or name longer than this is not one.
MAX_TEXT = 1000
#: Disk space that always stays free.
RESERVE_BYTES = 500_000_000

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

#: For other websites, looked at before the reasons above from "youtube_refused" on.
WEBSITE_REASONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "link_not_supported",
        (
            "unsupported url",
            "no suitable extractor",
            "no video formats",
            "requested format is not available",
            "unable to extract",
            "no video could be found",
        ),
    ),
    (
        "site_refused",
        (
            "log in",
            "login",
            "logged in",
            "registered users",
            "subscribers",
            "password",
            "impersonat",
            "http error 401",
        ),
    ),
    ("video_unavailable", ("http error 404", "http error 410", "geo restriction", "geo-restrict")),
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

    def __init__(self, code: str, message: str, *, needed: int = 0, free: int = 0) -> None:
        super().__init__(message)
        self.code = code
        #: With ``disk_full``, in bytes.
        self.needed = needed
        self.free = free


class NotPublic(BaseException):
    """A connection to an address that is not on the public internet.

    Not an ``Exception``: yt-dlp catches those and tries another way.
    """


def options(request: dict[str, Any], on_progress: Callable[[dict[str, Any]], None]) -> dict:
    """The complete configuration of yt-dlp. It reads no configuration files itself.

    One attempt, as an anonymous visitor. Nothing may be added here that gets
    around a refusal by YouTube (SPECIFICATION.md, 7.2); a test guards this list.
    """
    website = request["website"]
    return {
        "quiet": True,
        "noprogress": True,
        "logger": _Silent(),
        "allowed_extractors": WEBSITES if website else YOUTUBE,
        # Behind a proxy the guard cannot see where a connection ends.
        **({"proxy": ""} if website else {}),
        "noplaylist": True,
        "extractor_args": {"youtube": {"player_client": one_client(), "fetch_pot": ["never"]}},
        # yt-dlp pretends to be in another country unless told not to.
        "geo_bypass": False,
        "retries": 0,
        "extractor_retries": 0,
        "fragment_retries": 0,
        "skip_unavailable_fragments": False,
        "socket_timeout": 30,
        "format": "bv*+ba/b/ba/bv*" if website else "bv*+ba/b",
        # "res" is the short side, so this means 1080p for upright videos too. Every
        # WebView and FFmpeg build can play H.264 with AAC.
        "format_sort": ["res:1080", "vcodec:h264", "acodec:aac"],
        "merge_output_format": "mp4/mkv" if website else "mp4",
        "postprocessors": [
            {
                "key": "FFmpegVideoRemuxer",
                "preferedformat": "/".join([*(f"{e}>{e}" for e in KEPT_AS_IS), "mkv"])
                if website
                else "mp4",
            }
        ],
        "external_downloader": {"default": "native"},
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


def classify(error: BaseException, *, website: bool = False) -> str:
    """Turn an exception of yt-dlp into one of the codes in docs/API.md."""
    if isinstance(error, NotPublic):
        return "bad_link"
    if isinstance(error, Stop):
        return "site_refused" if website and error.code == "youtube_refused" else error.code
    inner = (getattr(error, "exc_info", None) or (None, None))[1]
    if any(getattr(item, "errno", None) == errno.ENOSPC for item in (error, inner)):
        return "disk_full"
    return classify_text(str(error), website=website) or "download_failed"


def network_failure(error: BaseException) -> str | None:
    """The code when there was no connection, instead of an answer of the website."""
    from yt_dlp.networking.exceptions import SSLError, TransportError

    inner = (getattr(error, "exc_info", None) or (None, None))[1]
    causes = (error, inner, getattr(inner, "cause", None))
    if not any(isinstance(c, TransportError) and not isinstance(c, SSLError) for c in causes):
        return None
    text = str(error).lower()
    # Only Linux tells a missing connection apart from a name that does not exist.
    offline = ("temporary failure in name resolution", "network is unreachable")
    return "offline" if any(phrase in text for phrase in offline) else "site_unreachable"


def classify_text(text: str, *, website: bool = False) -> str | None:
    # yt-dlp starts with "[youtube] <id>: ", and an id can contain any word.
    text = re.sub(r"\[[\w:]+\] \S+: ", "", text).lower().replace("\u2019", "'")
    reasons = REASONS
    if website:
        first = next(i for i, (code, _) in enumerate(REASONS) if code == "youtube_refused")
        specific = tuple(item for item in REASONS[:first] if item[0] != "download_failed")
        reasons = specific + WEBSITE_REASONS + (("site_refused", REASONS[first][1]),)
        reasons += REASONS[first + 1 :]
    return next(
        (code for code, phrases in reasons if any(phrase in text for phrase in phrases)), None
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


# --------------------------------------------------------------------------
# Other websites
# --------------------------------------------------------------------------


def is_public(address: str) -> bool:
    """Whether an IP address is on the internet, and not in some private network."""
    ip = ipaddress.ip_address(address.partition("%")[0])
    if isinstance(ip, ipaddress.IPv6Address):
        # Old ways to write an IPv4 address or a local one. Nobody uses them for a website.
        old = ("::/96", "::ffff:0:0:0/96")
        if ip.is_site_local or any(ip in ipaddress.ip_network(network) for network in old):
            return False
        # An IPv4 address can hide in these.
        nat64 = ip in ipaddress.ip_network("64:ff9b::/96")
        hidden = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF) if nat64 else ip.ipv4_mapped
        if inner := hidden or ip.sixtofour or (ip.teredo and ip.teredo[1]):
            return is_public(str(inner))
    return ip.is_global and not ip.is_multicast


def guard_connections(allowed: Iterable[tuple[str, int]] = ()) -> None:
    """Refuse every connection of this process to an address that is not public.

    The check is on the address a socket really connects to, so a redirect or another
    DNS answer than a moment ago makes no difference.
    """
    allowed = set(allowed)

    def check_address(connection: socket.socket, address: Any) -> None:
        if connection.family not in (socket.AF_INET, socket.AF_INET6):
            return
        host, port = address[0], address[1]
        with contextlib.suppress(ValueError):  # not an IP address, so refused below
            if (host, port) in allowed or is_public(host):
                return
        raise NotPublic("This address is not on the public internet.")

    def wrap(original: Callable[..., Any]) -> Callable[..., Any]:
        def guarded(self: socket.socket, address: Any) -> Any:
            check_address(self, address)
            return original(self, address)

        return guarded

    socket.socket.connect = wrap(socket.socket.connect)  # type: ignore[method-assign]
    socket.socket.connect_ex = wrap(socket.socket.connect_ex)  # type: ignore[method-assign]


def proxy_addresses() -> set[tuple[str, int]]:
    """The proxies of this computer, which may be in its own network."""
    found: set[tuple[str, int]] = set()
    for proxy in urllib.request.getproxies().values():
        parts = urlsplit(proxy if "//" in proxy else f"//{proxy}")
        with contextlib.suppress(OSError, ValueError):
            port = parts.port or {"https": 443, "http": 80}.get(parts.scheme, 1080)
            for *_, address in socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM):
                found.add((str(address[0]), int(address[1])))
    return found


def restrict_website(ydl: Any) -> None:
    """Keep yt-dlp from doing what a visitor would have to do or decide.

    No cookies that an extractor makes up, for example to confirm an age. No header that
    pretends to be elsewhere, no playlists, and no YouTube.
    """
    jar = ydl.cookiejar
    from_website = False
    extract_cookies, set_cookie = jar.extract_cookies, jar.set_cookie

    def extract(*args: Any) -> None:
        nonlocal from_website
        from_website = True
        try:
            extract_cookies(*args)
        finally:
            from_website = False

    jar.extract_cookies = extract
    jar.set_cookie = lambda cookie: set_cookie(cookie) if from_website else None

    urlopen, process = ydl.urlopen, ydl.process_ie_result

    def open_url(request: Any) -> Any:
        if is_youtube(getattr(request, "url", request)):
            raise Stop("link_not_supported", "This page shows a video of YouTube.")
        for name in ("Cookie", "X-Forwarded-For"):
            if name in getattr(request, "headers", {}):
                del request.headers[name]
        response = urlopen(request)
        if is_youtube(response.url):
            raise Stop("link_not_supported", "This address leads to YouTube.")
        return limited(response)

    def process_result(result: dict[str, Any], *args: Any, **kwargs: Any) -> Any:
        if result.get("_type") in ("playlist", "multi_video"):
            entries = result.get("entries")
            if not isinstance(entries, list) or len(entries) != 1:
                raise Stop("link_is_playlist", "This page has more than one video.")
            result = entries[0]
        if "formats" in result:
            result = result | {"formats": usable_formats(result["formats"])}
        return process(result, *args, **kwargs)

    ydl.urlopen, ydl.process_ie_result = open_url, process_result


def is_youtube(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return any(host == name or host.endswith(f".{name}") for name in YOUTUBE_HOSTS)


def limited(response: Any) -> Any:
    """yt-dlp reads a page in one go, however large. It fetches a video in pieces."""
    read = response.read

    def read_answer(amount: int | None = None) -> bytes:
        if amount is not None:
            return read(amount)
        parts, size = [], 0
        while part := read(65536):
            parts.append(part)
            size += len(part)
            if size > MAX_ANSWER_BYTES:
                raise Stop("link_not_supported", "This page is too large.")
        return b"".join(parts)

    response.read = read_answer
    return response


def usable_formats(formats: Any) -> list[dict[str, Any]]:
    """Choose mp4 when the website does not tell which codecs it offers.

    yt-dlp then goes by the size of the picture, and might take a kind of video that
    has to be converted while there is an mp4 next to it.
    """
    from yt_dlp.utils import determine_ext

    formats = list(formats or [])
    if all(item.get("vcodec") for item in formats):
        return formats
    known = [(item, item.get("ext") or determine_ext(item.get("url"))) for item in formats]
    mp4 = [item for item, ext in known if ext in MP4 and item.get("vcodec") != "none"]
    sound = [item for item in formats if item.get("vcodec") == "none"]
    return mp4 + sound if mp4 else formats


def refuse_other_programs() -> None:
    """FFmpeg and the like would make connections the guard cannot see."""
    from yt_dlp.downloader.external import ExternalFD

    def refuse(*_: Any) -> None:
        raise Stop("download_failed", "This kind of video needs another program.")

    ExternalFD.real_download = refuse


@contextlib.contextmanager
def session(
    request: dict[str, Any],
    on_progress: Callable[[dict[str, Any]], None],
    answer: Callable[[Any], Any] | None = None,
) -> Iterator[Any]:
    """yt-dlp with all our rules. ``answer`` takes the place of the network in a rehearsal."""
    from yt_dlp import YoutubeDL

    refuse_other_programs()
    with YoutubeDL(options(request, on_progress)) as ydl:
        if answer:
            ydl.urlopen = answer
        if request["website"]:
            restrict_website(ydl)
        else:
            ydl.add_info_extractor(one_attempt())
        yield ydl


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------


def expected_bytes(info: dict[str, Any]) -> int:
    """Size of the chosen formats together. 0 when the website does not say."""
    duration = info.get("duration") or 0
    sizes = [
        item.get("filesize")
        or item.get("filesize_approx")
        or (item.get("tbr") or 0) * 1000 / 8 * duration
        for item in info.get("requested_formats") or [info]
    ]
    return int(sum(sizes)) if all(sizes) else 0


def get_details(ydl: Any, request: dict[str, Any]) -> dict[str, Any]:
    """Ask about the video and refuse what may not be downloaded. Fetches no media."""
    info = ydl.extract_info(request["url"], download=False)
    if not info:
        raise Stop("video_unavailable", "The website gave no details.")
    if info.get("_type", "video") != "video" or (
        not request["website"] and info.get("id") != request["video_id"]
    ):
        raise Stop("video_unavailable", "The answer is something else than this video.")
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
        raise Stop("video_is_live", "The video is live or still has to start.")
    if request["website"]:
        if (info.get("age_limit") or 0) >= ADULT_AGE:
            raise Stop("video_age_restricted", "The video is only for adults.")
        chosen = info.get("requested_formats") or [info]
        if not {item.get("protocol") for item in chosen} <= PROTOCOLS:
            raise Stop("link_not_supported", "yt-dlp cannot fetch this by itself.")
        if all(item.get("acodec") == "none" for item in chosen):
            raise Stop("no_audio", "The video has no sound.")
    return info


def look_up(request: dict[str, Any], emit: Callable[..., None]) -> None:
    """Tell what a link leads to, before the user decides anything."""
    with session(request, lambda _: None) as ydl:
        info = get_details(ydl, request)
    # Only an extractor for this website knows its permanent address. The generic one
    # repeats where a redirect ended, which can be a temporary place.
    own_address = info.get("extractor_key") not in (None, *ANY_PAGE)
    emit(
        event="done",
        url=_cut(info.get("webpage_url")) if own_address else None,
        title=_cut(title_of(info)),
        channel=_cut(maker_of(info, request)),
        duration_s=info.get("duration"),
        estimated_bytes=expected_bytes(info),
        license=licence_name(info.get("license")),
    )


def _cut(text: Any) -> str | None:
    return text[:MAX_TEXT] if isinstance(text, str) else None


def title_of(info: dict[str, Any]) -> Any:
    """Without the number that yt-dlp adds for the first video of a page."""
    title = info.get("title")
    numbered = info.get("extractor_key") in ANY_PAGE and str(info.get("id")).endswith("-1")
    return title.removesuffix(" (1)") if numbered and isinstance(title, str) else title


_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.\w+")


def maker_of(info: dict[str, Any], request: dict[str, Any]) -> str | None:
    """Who made the video. On other websites the uploader is often somebody else."""
    names: list[Any] = [info.get("channel"), info.get("uploader")]
    if request["website"]:
        lists = [*(info.get("creators") or []), *(info.get("artists") or [])]
        names = [info.get("creator"), info.get("artist"), *lists[:1], *names]
    usable = (n for n in names if isinstance(n, str) and n.strip() and not _EMAIL.search(n))
    return next(usable, None)


_VERSION = r"(?:[ -]v?\d\.\d(?: (?:International|Unported|Generic|Universal|[A-Z][a-z]+))?)?"
_PAGE = r"(?:/[a-z]{2,8})?/?(?:(?:deed|legalcode)(?:\.[\w-]+)?)?"
_SITE = r"https?://(?:www\.)?creativecommons\.org"
_ATTRIBUTION = "Creative Commons Attribution"
_LICENCES = tuple(
    (name, re.compile("|".join(forms), re.IGNORECASE))
    for name, forms in {
        "CC BY": (
            rf"CC[ -]BY{_VERSION}",
            r"by",  # Vimeo
            rf"{_ATTRIBUTION}{_VERSION}(?: licen[sc]e)?",
            rf"{_ATTRIBUTION} licen[sc]e \(reuse allowed\)",  # YouTube
            rf"{_SITE}/licenses/by/\d\.\d{_PAGE}",
        ),
        "CC BY-SA": (
            rf"CC[ -]BY-SA{_VERSION}",
            r"by-sa",
            rf"{_ATTRIBUTION}[ -]Share[ -]?Alike{_VERSION}(?: licen[sc]e)?",
            rf"{_SITE}/licenses/by-sa/\d\.\d{_PAGE}",
        ),
        "CC0": (
            rf"CC[ -]?0{_VERSION}",
            rf"Creative Commons Zero{_VERSION}",
            rf"{_SITE}/publicdomain/zero/1\.0{_PAGE}",
        ),
    }.items()
)


def licence_name(text: Any) -> str | None:
    """The name for the credit, when this licence allows clips to be made and sold.

    Only complete, known names and addresses count. Any other text can say "not", "NC",
    or "ND" in some way we do not see, and then the user needs permission.
    """
    if not isinstance(text, str) or len(text) > MAX_TEXT:
        return None
    text = " ".join(text.split())
    return next((name for name, pattern in _LICENCES if pattern.fullmatch(text)), None)


class TooLarge(Stop):
    """The user has to agree first. ``size`` is what is known by now, 0 for nothing."""

    def __init__(self, size: int) -> None:
        super().__init__("confirm_large", "The video is larger than expected.")
        self.size = size


def _free(request: dict[str, Any]) -> int:
    """Without the room that other downloads and exports still need."""
    return int(shutil.disk_usage(request["folder"]).free) - int(request.get("promised_bytes", 0))


def check_size(info: dict[str, Any], request: dict[str, Any]) -> int:
    """Look at the size before any media is downloaded, and return it."""
    size = expected_bytes(info)
    if not request["confirmed_large"] and (
        size > request["large_bytes"] or (info.get("duration") or 0) > request["large_duration_s"]
    ):
        raise TooLarge(size)
    # Picture and sound arrive as two files and exist twice while they are merged.
    needed, free = 2 * size + RESERVE_BYTES, _free(request)
    if free < needed:
        raise Stop("disk_full", "Not enough free disk space.", needed=needed, free=max(0, free))
    return size


class Progress:
    """Adds up the separate files of one download, and guards a size nobody told us."""

    def __init__(self, emit: Callable[..., None], request: dict[str, Any]) -> None:
        self.total = 0
        self._emit = emit
        self._request = request
        self._finished = 0
        self._last = 0.0

    def __call__(self, status: dict[str, Any]) -> None:
        done = status.get("downloaded_bytes") or 0
        this_file = int(status.get("total_bytes") or status.get("total_bytes_estimate") or 0)
        finished = status["status"] == "finished"
        self._check(self._finished + max(done, this_file), this_file - done)
        total = self.total or this_file
        if total and (finished or time.monotonic() - self._last > PROGRESS_INTERVAL_S):
            self._last = time.monotonic()
            self._emit(event="progress", fraction=min(1.0, (self._finished + done) / total))
        if finished:
            self._finished += done

    def _check(self, size: int, to_come: int) -> None:
        if size > self._request["large_bytes"] and not self._request["confirmed_large"]:
            raise TooLarge(size)
        needed = RESERVE_BYTES + max(0, to_come)
        free = shutil.disk_usage(self._request["folder"]).free
        if free < needed:
            raise Stop("disk_full", "The disk is getting full.", needed=needed, free=free)


def download(request: dict[str, Any], emit: Callable[..., None]) -> None:
    progress = Progress(emit, request)
    with session(request, progress) as ydl:
        info = get_details(ydl, request)
        if request["creative_commons"] and not licence_name(info.get("license")):
            raise Stop("license_changed", "The website now reports another licence.")
        progress.total = check_size(info, request)
        emit(event="started", size=progress.total)
        # The same way yt-dlp continues from saved details, so the website is asked once.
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
    if problem := website_problem(request):
        raise RuntimeError(f"This version of yt-dlp breaks a rule for links: {problem}.")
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
        request = request | {
            "website": False,
            "url": f"https://www.youtube.com/watch?v={self.VIDEO_ID}",
            "video_id": self.VIDEO_ID,
        }
        with session(request, lambda _: None, self._answer) as ydl:
            try:
                get_details(ydl, request)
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


class WebsiteRehearsal:
    """Plays a website without any network. The address decides what is on the page."""

    PAGES = {
        "/embed": '<iframe src="https://www.youtube.com/embed/rehearsal-1"></iframe>',
        "/list": '<video src="/a.mp4"></video><video src="/b.mp4"></video>',
        "/adults": '<meta name="rating" content="RTA-5042-1996-1400-1577-RTA">'
        '<video src="/a.mp4"></video>',
    }

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.private_headers = False

    def answer(self, request: Any) -> Any:
        from yt_dlp.networking.common import Response

        url = getattr(request, "url", request)
        headers = getattr(request, "headers", {})
        self.asked.append(url)
        self.private_headers |= "Cookie" in headers or "X-Forwarded-For" in headers
        page = self.PAGES.get(urlsplit(url).path)
        kind = "video/mp4" if page is None else "text/html"
        body = b"\0" * 1024 if page is None else f"<title>Test</title>{page}".encode()
        return Response(io.BytesIO(body), url=url, headers={"Content-Type": kind})


def _is_refused(start: Callable[..., Any]) -> bool:
    try:
        start(None, "", {})
    except Stop:
        return True
    except Exception:
        return False
    return False


def website_problem(request: dict[str, Any]) -> str | None:
    """The first rule for other websites that this copy of yt-dlp does not follow."""
    from yt_dlp.downloader import external
    from yt_dlp.networking.common import Request

    request = request | {"website": True}
    for path, outcome in (
        ("/clip.mp4", None),
        ("/embed", "link_not_supported"),
        ("/list", "link_is_playlist"),
        ("/adults", "video_age_restricted"),
    ):
        rehearsal = WebsiteRehearsal()
        found = None
        with session(request, lambda _: None, rehearsal.answer) as ydl:
            try:
                get_details(ydl, request | {"url": f"https://website.example{path}"})
            except Exception as error:
                found = classify(error, website=True)
        if found != outcome or any("youtube" in url for url in rehearsal.asked):
            return f"{path} gives {found}"

    rehearsal = WebsiteRehearsal()
    with session(request, lambda _: None, rehearsal.answer) as ydl:
        ydl.get_info_extractor("Generic")._set_cookie("website.example", "adult", "yes")
        if list(ydl.cookiejar):
            return "cookies"
        made_up = {"Cookie": "adult=yes", "X-Forwarded-For": "203.0.113.1"}
        ydl.urlopen(Request("https://website.example/clip.mp4", headers=made_up))
        if rehearsal.private_headers:
            return "headers"

    programs = [
        getattr(item, "real_download")  # noqa: B009 - the type is only known at run time
        for item in vars(external).values()
        if isinstance(item, type) and issubclass(item, external.ExternalFD)
    ]
    if len(programs) < 2 or not all(_is_refused(start) for start in programs):
        return "other programs"

    for address in ("http://127.0.0.1:9/", "https://127.0.0.1:9/"):
        with session(request, lambda _: None) as ydl:
            try:
                ydl.urlopen(address).close()
            except NotPublic:
                continue
            except Exception as error:
                return f"private address: {type(error).__name__}"
        return "private address"
    return None


# --------------------------------------------------------------------------
# What a page offers for previews
# --------------------------------------------------------------------------

#: The part of a page with its description, and the picture that goes with it.
MAX_PAGE_BYTES = 3_000_000
MAX_PICTURE_BYTES = 15_000_000
PREVIEW_TIMEOUT_S = 20
PREVIEW_PICTURE = "preview"

#: The first one that is there counts.
_TITLES = ("og:title", "twitter:title")
_DESCRIPTIONS = ("og:description", "twitter:description", "description")
_PICTURES = ("og:image:secure_url", "og:image:url", "og:image", "twitter:image")


class _Head(HTMLParser):
    """Reads what a page says about itself, and nothing else of it."""

    def __init__(self) -> None:
        super().__init__()
        self.said: dict[str, str] = {}
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._in_title = tag == "title" and "title" not in self.said
        if tag == "meta":
            given = dict(attrs)
            name = (given.get("property") or given.get("name") or "").lower()
            if name and (content := given.get("content")):
                self.said.setdefault(name, content[:MAX_TEXT])

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.said["title"] = (self.said.get("title", "") + data)[:MAX_TEXT]

    def handle_endtag(self, tag: str) -> None:
        self._in_title = False

    def first(self, names: Iterable[str]) -> str:
        return next((self.said[name].strip() for name in names if name in self.said), "")


class _CarefulRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, url: str):
        _check_page(url)
        return super().redirect_request(req, fp, code, msg, headers, url)


def _check_page(url: str) -> None:
    if is_youtube(url):
        raise Stop("link_not_supported", "This address leads to YouTube.")
    if urlsplit(url).scheme != "https" and not os.environ.get("TEST_PLAIN_HTTP"):
        raise Stop("link_not_supported", "Only https addresses.")


def preview(request: dict[str, Any], emit: Callable[..., None]) -> None:
    """Fetch what a page itself offers for showing a link to it: Open Graph.

    One page and one picture, as a chat app does. No scripts, cookies, or other pages.
    """
    # Behind a proxy the guard cannot see where a connection ends.
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=_certificates()),
        _CarefulRedirects(),
    )
    opener.addheaders = [("User-Agent", "Mozilla/5.0 (compatible; TrendKnip link preview)")]
    kind, content, address = _fetch(opener, request["url"], MAX_PAGE_BYTES, cut=True)
    if "html" not in kind:
        raise Stop("link_not_supported", "This is not a web page.")
    head = _Head()
    charset = re.search(r"charset=[\"']?([\w-]+)", kind)
    try:
        head.feed(content.decode(charset[1] if charset else "utf-8", errors="replace"))
    except LookupError:
        head.feed(content.decode("utf-8", errors="replace"))
    if picture := head.first(_PICTURES):
        try:
            _, data, _ = _fetch(opener, urljoin(address, picture), MAX_PICTURE_BYTES)
            Path(request["folder"], PREVIEW_PICTURE).write_bytes(data)
        except (OSError, Stop, ValueError):
            picture = ""  # then only the description
    emit(
        event="done",
        title=head.first((*_TITLES, "title")),
        description=head.first(_DESCRIPTIONS),
        has_picture=bool(picture),
    )


def _fetch(opener: Any, url: str, limit: int, *, cut: bool = False) -> tuple[str, bytes, str]:
    _check_page(url)
    try:
        with opener.open(url, timeout=PREVIEW_TIMEOUT_S) as response:
            data = response.read(limit + 1)
            kind, address = response.headers.get("Content-Type", "").lower(), response.url
    except urllib.error.HTTPError as error:
        gone = error.code in (404, 410)
        code = "video_unavailable" if gone else "site_refused"
        raise Stop(code, f"HTTP {error.code}") from error
    except (OSError, HTTPException) as error:
        raise Stop("site_unreachable", type(error).__name__) from error
    if len(data) > limit and not cut:
        raise Stop("link_not_supported", "The picture is too large.")
    return kind, data[:limit], address


def _certificates() -> ssl.SSLContext:
    context = ssl.create_default_context()
    with contextlib.suppress(ImportError):  # the Python of a Mac app knows none by itself
        import certifi

        context.load_verify_locations(certifi.where())
    return context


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
    # yt-dlp looks here for programs that make their own connections.
    os.environ["PATH"] = ""
    website = request.get("website", True)
    guard_connections(() if website else proxy_addresses())
    if request.get("library"):
        sys.path.insert(0, request["library"])
    try:
        actions = {
            "download": download,
            "look_up": look_up,
            "self_test": self_test,
            "preview": preview,
        }
        actions[request["action"]](request, emit)
    except (Exception, NotPublic) as error:
        code = classify(error, website=website)
        looking_up = request["action"] == "look_up"
        if code == "download_failed" and (website or looking_up):
            failure = network_failure(error)
            code = failure if failure and (looking_up or failure != "offline") else code
        message = f"{type(error).__name__}: {error}"[:500]
        numbers = {name: getattr(error, name, 0) for name in ("size", "needed", "free")}
        emit(event="error", code=code, message=message, **numbers)
        sys.exit(1)


if __name__ == "__main__":
    main()
