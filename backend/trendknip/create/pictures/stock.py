"""Free stock videos of Pexels and Pixabay, with the user's own free key.

Only a few words of the picture wish go there: not what is said, not the prompt. The terms
of both, and why this way of using them fits, are in docs/DECISIONS.md.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from ... import config, files, paths
from ...importers.base import ImportFailed
from ...pipeline.captions import clean_text
from .. import footage
from ..model import Cost, Picture
from .base import Fetch, PictureError, SourceState, Wish
from .web import download, get_json, is_allowed

#: Both ask to keep an answer for a day instead of asking again.
KEEP_ANSWER_S = 24 * 3600
#: Files that no video used for this long go, and the oldest go when there are too many.
KEEP_FILE_S = 30 * 24 * 3600
MAX_FOLDER = 3_000_000_000
MAX_WORDS = 5

#: Words that find nothing, or everything.
_EMPTY = """
a an and are as at be by for from has have he her him his i in into is it its of on or she that
the their them there they this to was with who while then than just very somebody someone
something picture image video shot scene shows showing close up view background blocky cartoon
style character player
"""
#: Brands: no official pictures of a game or its characters end up in a video.
_BRAND_NAMES = """
roblox minecraft fortnite nintendo mario pokemon disney marvel lego playstation xbox netflix
youtube tiktok
"""
BRANDS = frozenset(_BRAND_NAMES.split())
_LEFT_OUT = frozenset(_EMPTY.split()) | BRANDS


@dataclass(frozen=True)
class Clip:
    """One stock video. Kept on the disk, so its address is not asked again."""

    id: str
    address: str
    page: str
    maker: str
    duration_s: float
    portrait: bool = True


def folder() -> Path:
    return paths.root() / "stock"


def search_words(text: str) -> str:
    """The words that go to the website."""
    words = re.findall(r"[a-z]+", text.lower())
    kept = [word for word in words if word not in _LEFT_OUT and len(word) > 2]
    return " ".join(dict.fromkeys(kept[:MAX_WORDS]))


class Stock(ABC):
    kind: Literal["image", "video", "both"] = "video"
    id: str
    name: str
    secret: str
    #: Where the pages and the files of the website are.
    page_hosts: tuple[str, ...]
    file_hosts: tuple[str, ...]

    def state(self) -> SourceState:
        try:
            present = bool(config.get_secret(self.secret, config.load().address_for(self.secret)))
        except config.SecretStorageError:
            return SourceState(False, "keyring_unavailable", needs_key=True, online=True)
        code = None if present else "stock_no_key"
        return SourceState(present, code, needs_key=True, online=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        return None

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        query = search_words(wish.text)
        if not query:
            return None
        gone = {picture.ref for picture in used if picture.source == self.id}
        clips = [clip for clip in self._search(query) if clip.id not in gone]
        # A short one would stand still at the end.
        clips = [clip for clip in clips if clip.duration_s >= wish.duration_s + 0.3]
        if not clips:
            return None
        clip = max(clips, key=lambda clip: _fits(clip, query))  # the first of the best ones
        credit = f"{clip.maker or self.name} / {self.name}: {clip.page}"
        return Picture(source=self.id, ref=clip.id, kind="video", credit=credit[:500])

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        """One copy that all videos share."""
        if not picture.ref.isdigit():
            raise PictureError("picture_missing", "This is not a video of the website.")
        target = folder() / f"{self.id}-{picture.ref}.mp4"
        if not target.is_file():
            clip = self._remembered(picture.ref) or self._look_up(picture.ref)
            if clip is None:
                raise PictureError("picture_missing", "The website does not have it any more.")
            download(clip.address, self.file_hosts, target, to)
            try:
                footage.check(target)
            except ImportFailed as exc:
                target.unlink(missing_ok=True)
                raise PictureError("picture_failed", str(exc)) from exc
        with contextlib.suppress(OSError):
            target.touch()  # when it was used last
        to.progress(1.0)
        return target

    def _key(self) -> str:
        try:
            key = config.get_secret(self.secret, config.load().address_for(self.secret))
        except config.SecretStorageError as exc:
            raise PictureError("keyring_unavailable", str(exc), final=True) from exc
        if not key:
            raise PictureError("stock_no_key", "There is no key.", final=True)
        return key

    def _search(self, query: str) -> list[Clip]:
        kept = folder() / "answers" / f"{self.id}-{_name(query)}.json"
        with contextlib.suppress(OSError, ValueError, TypeError):
            if time.time() - kept.stat().st_mtime < KEEP_ANSWER_S:
                return [Clip(**clip) for clip in json.loads(kept.read_text(encoding="utf-8"))]
        clips = self._parse(self._ask(self._key(), query=query))
        self._remember(clips)
        _write(kept, [asdict(clip) for clip in clips])
        return clips

    def _remember(self, clips: Sequence[Clip]) -> None:
        for clip in clips:
            _write(folder() / "answers" / f"{self.id}-{clip.id}.json", asdict(clip))

    def _remembered(self, clip_id: str) -> Clip | None:
        with contextlib.suppress(OSError, ValueError, TypeError):
            file = folder() / "answers" / f"{self.id}-{clip_id}.json"
            return Clip(**json.loads(file.read_text(encoding="utf-8")))
        return None

    def _look_up(self, clip_id: str) -> Clip | None:
        clips = self._parse(self._ask(self._key(), clip_id=clip_id))
        self._remember(clips)
        return next((clip for clip in clips if clip.id == clip_id), None)

    def _parse(self, answer: Any) -> list[Clip]:
        """Everything usable in an answer. What does not look as expected is left out."""
        clips = []
        for item in self._items(answer):
            try:
                clip = self._clip(item)
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            if (
                clip
                and clip.id.isdigit()
                and is_allowed(clip.address, self.file_hosts)
                and is_allowed(clip.page, self.page_hosts)
            ):
                clips.append(clip)
        return clips

    @abstractmethod
    def _ask(self, key: str, *, query: str = "", clip_id: str = "") -> Any: ...

    @abstractmethod
    def _items(self, answer: Any) -> list[Any]: ...

    @abstractmethod
    def _clip(self, item: Any) -> Clip | None: ...


#: The same in other words, for when nothing was found. Common ones that a stock has.
_SYNONYMS = {
    "woman": "person", "man": "person", "friends": "people", "couple": "people",
    "photo": "picture", "phone": "smartphone", "hands": "hand", "client": "customer",
    "workshop": "work", "studio": "room", "bicycle": "bike", "mechanic": "repair",
    "frustrated": "stressed", "worried": "thinking", "delicious": "fresh", "salon": "barber",
}  # fmt: skip
_DARK = re.compile(r"\b(?:night|dark|silhouette|black-and-white|monochrome)\b")


def other_words(text: str) -> list[str]:
    """Two more searches for the same: with other words, and with fewer."""
    words = search_words(text).split()
    other = [_SYNONYMS.get(word, word) for word in words]
    return [query for query in (" ".join(other), " ".join(words[:3])) if query]


def _fits(clip: Clip, query: str) -> int:
    """The address of a page says what is in the clip. Upright and light go together best."""
    about = urlsplit(clip.page).path.lower()
    found = sum(word[:5] in about for word in query.split())
    dark = bool(_DARK.search(about)) and not _DARK.search(query)
    return 2 * found + 2 * clip.portrait - 3 * dark


def _name(query: str) -> str:
    return hashlib.sha256(query.encode()).hexdigest()[:24]


def _write(file: Path, content: Any) -> None:
    # Only saves a question. Without room on the disk it is asked again.
    with contextlib.suppress(OSError):
        file.parent.mkdir(parents=True, exist_ok=True)
        files.write_text(file, json.dumps(content))


def _best(versions: list[dict[str, Any]], address: str) -> dict[str, Any] | None:
    """The smallest one that fills 1080 x 1920, or else the largest."""

    def scale(version: dict[str, Any]) -> float:
        return max(1080 / int(version["width"]), 1920 / int(version["height"]))

    usable = [
        v for v in versions if v.get(address) and int(v.get("width") or 0) and v.get("height")
    ]
    if not usable:
        return None
    enough = [version for version in usable if scale(version) <= 1]
    return max(enough, key=scale) if enough else min(usable, key=scale)


class Pexels(Stock):
    id = "pexels"
    name = "Pexels"
    secret = "pexels_api_key"  # noqa: S105 - a name
    page_hosts = ("www.pexels.com",)
    file_hosts = ("videos.pexels.com",)

    def _ask(self, key: str, *, query: str = "", clip_id: str = "") -> Any:
        base = config.DEFAULT_ADDRESSES[self.secret]
        headers = {"Authorization": key}
        if clip_id:
            return get_json(f"{base}/videos/videos/{clip_id}", params={}, headers=headers)
        params: dict[str, str | int] = {"query": query, "orientation": "portrait", "per_page": 40}
        return get_json(f"{base}/videos/search", params=params, headers=headers)

    def _items(self, answer: Any) -> list[Any]:
        if not isinstance(answer, dict):
            return []
        videos = answer.get("videos", [answer])
        return videos if isinstance(videos, list) else []

    def _clip(self, item: Any) -> Clip | None:
        versions = [v for v in item["video_files"] if v.get("file_type") == "video/mp4"]
        version = _best(versions, "link")
        maker = clean_text(str(item["user"]["name"]))[:80]
        address = str(version["link"]) if version else ""
        return Clip(
            str(int(item["id"])),
            address,
            clean_text(str(item["url"])),
            maker,
            float(item["duration"]),
            int(item.get("width") or 0) <= int(item.get("height") or 0),
        )


class Pixabay(Stock):
    id = "pixabay"
    name = "Pixabay"
    secret = "pixabay_api_key"  # noqa: S105 - a name
    page_hosts = ("pixabay.com",)
    file_hosts = ("cdn.pixabay.com",)

    def _ask(self, key: str, *, query: str = "", clip_id: str = "") -> Any:
        params: dict[str, str | int] = {"key": key, "safesearch": "true", "per_page": 50}
        params |= {"id": clip_id} if clip_id else {"q": query, "lang": "en"}
        base = config.DEFAULT_ADDRESSES[self.secret]
        try:
            return get_json(f"{base}/api/videos/", params=params, headers={})
        except PictureError as exc:
            # Pixabay answers 400 to a wrong key as well.
            if exc.code == "picture_failed" and "400" in str(exc):
                raise PictureError("stock_key_invalid", "Refused.", final=True) from exc
            raise

    def _items(self, answer: Any) -> list[Any]:
        hits = answer.get("hits", []) if isinstance(answer, dict) else []
        return hits if isinstance(hits, list) else []

    def _clip(self, item: Any) -> Clip | None:
        versions = [v for v in item["videos"].values() if isinstance(v, dict)]
        version = _best(versions, "url")
        maker = clean_text(str(item["user"]))[:80]
        address = str(version["url"]) if version else ""
        page = clean_text(str(item["pageURL"]))
        upright = version is not None and int(version["width"]) <= int(version["height"])
        length = float(item["duration"])
        return Clip(str(int(item["id"])), address, page, maker, length, upright)


def clean_up() -> None:
    """Remove old answers and files. A file that is needed again is fetched again."""
    now = time.time()
    for file in (folder() / "answers").glob("*.json"):
        with contextlib.suppress(OSError):
            if now - file.stat().st_mtime > KEEP_ANSWER_S:
                file.unlink()
    kept = []
    for file in folder().glob("*"):
        with contextlib.suppress(OSError):
            if file.is_file():
                state = file.stat()
                kept.append((state.st_mtime, state.st_size, file))
    size = sum(entry[1] for entry in kept)
    for used, bytes_, file in sorted(kept, key=lambda entry: entry[0]):
        if now - used > KEEP_FILE_S or size > MAX_FOLDER or ".part" in file.name:
            with contextlib.suppress(OSError):
                file.unlink()
                size -= bytes_
