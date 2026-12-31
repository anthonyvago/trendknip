"""A pasted link: which address it is, and what it leads to (SPECIFICATION.md, 7.2)."""

from __future__ import annotations

import asyncio
import re
import shutil
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit, urlunsplit

from . import paths, rights
from .db import feed_store, links_store, rights_store
from .db.links_store import Link
from .db.models import new_id
from .errors import JobError
from .importers import refusals
from .importers.ytdlp_engine import WorkerError, looking_up, run_worker
from .importers.ytdlp_worker import is_public
from .pipeline.captions import clean_text
from .updates import ytdlp as versions

MAX_URL = 2000
MAX_TEXT = 300
#: How long a lookup waits for an earlier one that was just cancelled.
WAIT_S = 2

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
_YOUTUBE_HOSTS |= {"youtube-nocookie.com", "www.youtube-nocookie.com"}
_SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
_VIDEO_PATHS = {"shorts", "live", "embed", "v"}
_LIST_PATHS = {"playlist", "channel", "c", "user"}


class LinkError(JobError):
    """This link leads to nothing we can use. ``code`` is explained in docs/API.md."""


@dataclass(frozen=True)
class Address:
    url: str
    video_id: str | None = None


# --------------------------------------------------------------------------
# The address
# --------------------------------------------------------------------------


def parse(text: str) -> Address:
    """Check a pasted address. The process with yt-dlp checks where it really leads."""
    text = text.strip()
    if "://" not in text:
        text = f"https://{text}"
    if len(text) > MAX_URL or re.search(r"[\s\x00-\x1f\x7f\\]", text):
        raise LinkError("bad_link", "This is not an address.")
    try:
        parts = urlsplit(text)
        host, port = (parts.hostname or "").rstrip("."), parts.port
        host = f"[{host}]" if ":" in host else host.encode("idna").decode()
    except ValueError as exc:  # also an impossible port or name
        raise LinkError("bad_link", "This is not an address.") from exc
    if parts.scheme not in ("https", "http") or "@" in parts.netloc or port not in (None, 443, 80):
        raise LinkError("bad_link", "Only plain https addresses.")
    if not _may_be_public(host):
        raise LinkError("bad_link", "This address is not on the public internet.")

    if host in _YOUTUBE_HOSTS or host in _SHORT_HOSTS:
        video_id = _youtube_id(host, parts.path, parts.query)
        return Address(rights.video_url(video_id), video_id)
    return Address(urlunsplit(("https", host, parts.path or "/", parts.query, "")))


def site_name(address: Address | Link) -> str:
    host = urlsplit(address.url).hostname or ""
    return "YouTube" if address.video_id else host.removeprefix("www.")


def _may_be_public(host: str) -> bool:
    try:
        return is_public(host.strip("[]"))
    except ValueError:
        name, _, ending = host.rpartition(".")
        # An ending in digits is an IP address in some old notation.
        return bool(name) and not ending.isdigit() and ending not in ("local", "localhost")


def _youtube_id(host: str, path: str, query: str) -> str:
    folders = [part for part in path.split("/") if part]
    first = folders[0] if folders else ""
    if host in _SHORT_HOSTS:
        candidate = first
    elif first in _VIDEO_PATHS:
        candidate = folders[1] if len(folders) > 1 else ""
    elif first == "watch":
        candidate = parse_qs(query).get("v", [""])[0]
    else:
        candidate = ""
    if VIDEO_ID.fullmatch(candidate) and candidate != "videoseries":
        return candidate
    if first in _LIST_PATHS or first.startswith("@") or candidate == "videoseries":
        raise LinkError("link_is_playlist", "This is a list or a channel.")
    raise LinkError("link_not_supported", "This page of YouTube is not a video.")


# --------------------------------------------------------------------------
# What it leads to
# --------------------------------------------------------------------------


async def check(text: str) -> Link:
    """Look up a link. Only call this after a click of the user."""
    if not await asyncio.to_thread(rights.youtube_import_enabled):
        raise LinkError("module_off", "Importing with yt-dlp is turned off.")
    address = parse(text)
    known = None
    if address.video_id:
        known = await asyncio.to_thread(feed_store.get_video, address.video_id)
    if known:
        if known.live_state != "none":
            raise LinkError("video_is_live", "The video is live or still has to start.")
        link = Link(address.url, address.video_id)
    elif running := await asyncio.to_thread(_of_running_project, address):
        return running
    else:
        link = await _ask(address)
    return await asyncio.to_thread(links_store.save, link)


def _of_running_project(address: Address) -> Link | None:
    """What is already known, so the website is not asked again for the same video."""
    source = rights_store.find_by_url(address.url)
    if source is None or not rights_store.has_active_job(source.id):
        return None
    return links_store.find(address.url)


async def _claim() -> None:
    for _ in range(WAIT_S * 10):
        if looking_up.acquire(blocking=False):
            return
        if versions.is_working():
            raise LinkError("busy", "yt-dlp is being updated.")
        await asyncio.sleep(0.1)
    raise LinkError("link_busy", "Another link is being looked up.")


def _check_rest(address: Address) -> None:
    """The same question as a download, so YouTube is left alone in the same way."""
    if address.video_id and refusals.seconds_left(refusals.YOUTUBE):
        raise LinkError("youtube_paused", "YouTube refused a video a short time ago.")


async def _ask(address: Address) -> Link:
    _check_rest(address)
    await _claim()
    folder = paths.job_work_dir(new_id())  # after a crash, the clean-up of jobs finds it
    try:
        # Again: the lookup before this one can have been refused.
        _check_rest(address)
        folder.mkdir(parents=True)
        answer = await run_worker(
            "look_up",
            folder,
            library=await asyncio.to_thread(versions.library),
            url=address.url,
            website=address.video_id is None,
            video_id=address.video_id,
        )
    except WorkerError as exc:
        if exc.code == "youtube_refused":
            await asyncio.to_thread(refusals.refused, refusals.YOUTUBE)
        raise LinkError(exc.code, "yt-dlp could not look up this link.") from None
    except TimeoutError:
        raise LinkError("download_failed", "The website took too long.") from None
    finally:
        looking_up.release()
        await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)
    return Link(
        url=address.url if address.video_id else _permanent(answer.get("url"), address.url),
        video_id=address.video_id,
        title=_text(answer.get("title")) or site_name(address),
        channel=_text(answer.get("channel")),
        duration_s=_number(answer.get("duration_s")),
        estimated_bytes=int(_number(answer.get("estimated_bytes")) or 0) or None,
        license=answer.get("license"),
    )


def _permanent(answer: object, pasted: str) -> str:
    """The address the website itself uses, if that is a usable one."""
    try:
        address = parse(answer) if isinstance(answer, str) else None
    except LinkError:
        address = None
    return address.url if address and address.video_id is None else pasted


def _text(value: object) -> str | None:
    return (clean_text(value)[:MAX_TEXT] or None) if isinstance(value, str) else None


def _number(value: object) -> float | None:
    usable = isinstance(value, int | float) and 0 < value < 1e15
    return float(value) if usable else None  # type: ignore[arg-type]
