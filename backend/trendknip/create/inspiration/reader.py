"""Reading the examples of the user, one at a time and in the background.

Files are only looked at. What stays is a few small pictures, to show the user what the look
is based on, and the words and colours that came out.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote

from ... import config, files, links, paths
from ...db import look_store, rights_store
from ...db.look_store import Inspiration
from ...db.models import new_id
from ...errors import JobError, describe
from ...importers.base import ImportFailed
from ...importers.ytdlp_engine import WorkerError, run_worker
from ...importers.ytdlp_worker import PREVIEW_PICTURE
from ...pipeline.captions import clean_text
from ...providers import ProviderError, build_provider
from ...threads import run_in
from . import captions, finding, frames, sight
from .finding import Finding
from .measure import measure

log = logging.getLogger(__name__)

#: How many pictures the user sees of an example.
SHOWN = 4
SHOWN_SIDE = 320
MAX_NAME = 200
#: A small model on a slow computer can need minutes. After this the measured look is used.
LOOKING_S = 600
#: An example that no creation uses may still be in a prompt that is being written.
KEEP_UNUSED = timedelta(days=1)

#: Decoding a video takes the whole processor.
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="inspiration")
_tasks: dict[str, asyncio.Task[None]] = {}
_ID = re.compile(r"[0-9a-f]{16}")


@dataclass(frozen=True)
class Example:
    """What the user gave. One of these is filled in."""

    file: Path | None = None
    url: str | None = None
    text: str | None = None
    #: Name to show for a file that was uploaded.
    name: str | None = None
    #: The file is a temporary one of our own, and goes away after reading.
    owned: bool = False


@dataclass(frozen=True)
class _Read:
    finding: Finding
    pictures: frames.Seen | None = None
    limited: bool = False
    name: str | None = None


def folder_of(item_id: str) -> Path:
    return paths.root() / "inspiration" / item_id


def youtube_id(item: Inspiration) -> str | None:
    if item.url is None:
        return None
    try:
        return links.parse(item.url).video_id
    except links.LinkError:
        return None


def pictures_of(item_id: str) -> list[Path]:
    return sorted(folder_of(item_id).glob("*.jpg")) if _ID.fullmatch(item_id) else []


# --------------------------------------------------------------------------
# Starting and stopping
# --------------------------------------------------------------------------


async def start(example: Example, *, pictures_to_ai: bool) -> Inspiration:
    """Begin reading. Raises :class:`JobError` when it is clear at once that it cannot."""
    item = await asyncio.to_thread(_new, example)
    await asyncio.to_thread(look_store.add_inspiration, item)
    task = asyncio.create_task(_run(item, example, pictures_to_ai))
    _tasks[item.id] = task
    task.add_done_callback(lambda _: _tasks.pop(item.id, None))
    return item


async def remove(item_id: str) -> None:
    if task := _tasks.get(item_id):
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    await asyncio.to_thread(_forget, item_id)


async def stop() -> None:
    for task in list(_tasks.values()):
        task.cancel()
    await asyncio.gather(*_tasks.values(), return_exceptions=True)


def _forget(item_id: str) -> None:
    look_store.delete("inspirations", item_id)
    if _ID.fullmatch(item_id):
        shutil.rmtree(folder_of(item_id), ignore_errors=True)


def clean_up() -> None:
    """Remove the examples of creations that are gone. At the start, and every day."""
    for item_id in look_store.unused_inspirations(KEEP_UNUSED):
        if item_id not in _tasks:
            _forget(item_id)
    known = look_store.list_inspiration_ids()
    for folder in (paths.root() / "inspiration").glob("*"):
        if _ID.fullmatch(folder.name) and folder.name not in known and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)


def _new(example: Example) -> Inspiration:
    if example.url is not None:
        address = links.parse(example.url)
        return Inspiration(
            kind="link",
            name=links.site_name(address),
            url=address.url,
            limited=True,
        )
    if example.text is not None:
        if not example.text.strip() or len(example.text.encode()) > frames.MAX_TEXT_BYTES:
            raise ImportFailed("unreadable_text", "There is no text, or it is too long.")
        return Inspiration(kind="text", name=clean_text(example.text)[:60])
    assert example.file is not None
    if not example.file.is_absolute() or not example.file.is_file():
        raise ImportFailed("file_missing", "The file does not exist.")
    name = clean_text(example.name or example.file.name)[:MAX_NAME]
    suffix = example.file.suffix.lower()
    for kind, suffixes in (
        ("video", frames.VIDEO_SUFFIXES),
        ("picture", frames.PICTURE_SUFFIXES),
        ("text", frames.TEXT_SUFFIXES),
    ):
        if suffix in suffixes:
            return Inspiration.model_validate({"kind": kind, "name": name})
    raise ImportFailed("unsupported_example", f"{suffix or 'No suffix'} cannot be an example.")


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


async def _run(item: Inspiration, example: Example, pictures_to_ai: bool) -> None:
    try:
        read = await _read(item, example)
        found, seen_by_ai = read.finding, False
        if read.pictures:
            await run_in(_pool, _keep, item.id, read.pictures)
            if pictures_to_ai:
                found, seen_by_ai = await _look_with_ai(found, read.pictures)
        item = item.model_copy(
            update={
                "status": "ready",
                "finding": found,
                "limited": read.limited,
                "seen_by_ai": seen_by_ai,
                "name": read.name or item.name,
            }
        )
    except asyncio.CancelledError:
        raise
    except JobError as exc:
        # Not the message: it can hold the name of a file.
        log.warning("An example could not be read (%s).", exc.code)
        item = item.model_copy(update={"status": "failed", "error_code": exc.code})
    except Exception as exc:
        log.exception("Reading an example failed: %s", describe(exc))
        item = item.model_copy(update={"status": "failed", "error_code": "internal"})
    finally:
        if example.owned and example.file:
            await asyncio.to_thread(shutil.rmtree, example.file.parent, ignore_errors=True)
    await asyncio.to_thread(look_store.finish_inspiration, item)


async def _read(item: Inspiration, example: Example) -> _Read:
    if example.url is not None:
        return await _read_link(example.url)
    if example.text is not None:
        return _Read(finding.from_text(example.text))
    assert example.file is not None
    if item.kind == "text":
        text = await run_in(_pool, frames.read_text, example.file)
        return _Read(finding.from_text(text))
    open_it = frames.open_video if item.kind == "video" else frames.open_picture
    return await run_in(_pool, _measured, open_it, example.file)


def _measured(open_it: Callable[[Path], frames.Seen], file: Path) -> _Read:
    seen = open_it(file)
    found = finding.from_pictures(
        measure([frames.smaller(picture) for picture in seen.pictures]),
        shot_s=seen.shot_s,
        captions=captions.place(seen.pictures),
    )
    return _Read(found, seen)


async def _read_link(url: str) -> _Read:
    address = links.parse(url)
    if own := await asyncio.to_thread(_own_file, address.url):
        file, title = own
        read = await run_in(_pool, _measured, frames.open_video, file)
        return _Read(read.finding, read.pictures, name=title or None)
    if address.video_id:
        # YouTube forbids both reading its pages with a program and making something new of
        # what its API gives (docs/DECISIONS.md). The user can watch it and add a screenshot.
        return _Read(Finding(), limited=True)
    return await _read_page(address.url)


def _own_file(url: str) -> tuple[Path, str] | None:
    """The video itself, when the user has it in the app and chose a right to use it."""
    source = rights_store.find_by_url(url)
    if source is None or source.file_state != "present" or rights_store.get(source.id) is None:
        return None
    file = Path(source.path)
    return (file, source.title) if file.is_file() else None


async def _read_page(url: str) -> _Read:
    folder = paths.job_work_dir(new_id())  # after a crash, the clean-up finds it
    try:
        folder.mkdir(parents=True)
        answer = await run_worker("preview", folder, url=url)
        said = f"{_line(answer.get('title'))}\n{_line(answer.get('description'))}"
        told = finding.from_text(said)
        name = _line(answer.get("title"))[:MAX_NAME] or None
        picture = folder / PREVIEW_PICTURE
        if not answer.get("has_picture") or not picture.is_file():
            if told == Finding():
                raise ImportFailed("link_no_preview", "The page offers no picture or description.")
            return _Read(told, limited=True, name=name)
        read = await run_in(_pool, _measured, frames.open_picture, picture)
        given = told.model_dump(exclude_defaults=True)
        return _Read(read.finding.model_copy(update=given), read.pictures, True, name)
    except WorkerError as exc:
        raise ImportFailed(exc.code, "The page could not be read.") from None
    except TimeoutError:
        raise ImportFailed("site_unreachable", "The page took too long.") from None
    finally:
        await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)


def _line(value: object) -> str:
    return clean_text(unquote(value) if "%" in value else value) if isinstance(value, str) else ""


def _keep(item_id: str, seen: frames.Seen) -> None:
    folder = folder_of(item_id)
    for index, picture in enumerate(frames.spread(seen.pictures, SHOWN)):
        with files.atomic_path(folder / f"{index}.jpg") as temporary:
            temporary.write_bytes(frames.jpeg(frames.smaller(picture, SHOWN_SIDE)))


async def _look_with_ai(found: Finding, seen: frames.Seen) -> tuple[Finding, bool]:
    """Without an answer, what was measured is still a usable look."""
    settings = await asyncio.to_thread(config.load)
    if settings.active_provider == "quick":
        return found, False
    try:
        provider = build_provider(settings.active_provider, settings)
        provider.check_ready()
        if not await provider.can_see():
            return found, False
        picture = await run_in(_pool, lambda: frames.jpeg(frames.sheet(seen.pictures)))
        async with asyncio.timeout(LOOKING_S):
            return finding.with_sight(found, await sight.ask(provider, picture)), True
    except (TimeoutError, ProviderError, subprocess.SubprocessError, OSError) as exc:
        log.warning("No AI looked at an example (%s).", describe(exc))
        return found, False
