"""Video made by an AI, with the user's own key. This costs the user real money.

Everything about one service is in :class:`VideoModel` and one function that asks it, so a
service that stops, which happens often, is replaced here. Prices and their sources are in
docs/DECISIONS.md.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import hashlib
import json
import logging
import math
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ... import config, disk, files, paths
from ...importers.base import ImportFailed
from ...pipeline import ffmpeg
from .. import footage
from ..model import Cost, CostItem, Picture
from ..unsuitable import is_unsuitable
from .base import Fetch, PictureError, SourceState, Wish
from .person import light_for, person_for, without_names
from .stock import BRANDS
from .web import download, get_json, post_json

log = logging.getLogger(__name__)

#: When the prices below were looked up.
PRICES_FROM = "2027-01-01"


@dataclass(frozen=True)
class VideoModel:
    service: Literal["gemini"]
    name: str
    model: str
    resolution: str
    #: US dollars per second of video.
    price: float
    shortest_s: int
    longest_s: int


#: The cheapest one first. OpenAI has no video for programs since 24 September 2026.
MODELS = (VideoModel("gemini", "Google", "gemini-omni-1.2-flash", "720p", 0.07, 3, 15),)
API_HOST = "generativelanguage.googleapis.com"
MAX_VIDEO = 200_000_000
#: A paid video stays for as long as somebody may still make the whole again.
KEEP_S = 180 * 24 * 3600
#: How long Google may still be busy with a file after it answered.
READY_S = 300
POLL_S = 3.0


def folder() -> Path:
    return paths.root() / "ai-videos"


def _key(model: VideoModel) -> str | None:
    address = config.load().address_for(model.service)
    if address != config.DEFAULT_ADDRESSES[model.service]:
        return None
    return config.get_secret(model.service, address)


def chosen() -> VideoModel | None:
    return next((model for model in MODELS if _key(model)), None)


def seconds_for(model: VideoModel, duration_s: float) -> int:
    """Whole seconds are paid. A longer scene stays on its last picture."""
    return max(model.shortest_s, min(model.longest_s, math.ceil(duration_s - 0.25)))


class AiVideo:
    id = "ai_video"
    kind: Literal["image", "video", "both"] = "video"

    def state(self) -> SourceState:
        try:
            ready = chosen() is not None
            code = None if ready else "ai_video_no_key"
        except config.SecretStorageError:
            ready, code = False, "keyring_unavailable"
        return SourceState(ready, code, needs_key=True, costs=True, online=True, synthetic=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        model = chosen()
        if model is None or not wishes:
            return None
        seconds = sum(seconds_for(model, wish.duration_s) for wish in wishes)
        amount = round(model.price * seconds, 2)
        item = CostItem(source=self.id, count=len(wishes), amount=amount)
        return Cost(currency="USD", amount=amount, items=[item])

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """Decides what to ask. Nothing is sent or paid here."""
        model = chosen()
        if model is None or not wish.text.strip():
            return None
        taken = {picture.ref for picture in used if picture.source == self.id}
        asked = f"{model.model}|{seconds_for(model, wish.duration_s)}|{prompt_for(wish)}"
        digest = hashlib.sha256(asked.encode()).hexdigest()[:24]
        variant = 0
        while (ref := f"{model.service}-{variant}-{digest}") in taken:
            variant += 1
        credit = f"Video made with AI ({model.name})"
        return Picture(source=self.id, ref=ref, kind="video", credit=credit)

    def is_bought(self, picture: Picture) -> bool:
        """Paid for earlier: the file is here, or still at the service."""
        if not _is_ref(picture.ref):
            return False
        return _file(picture.ref).is_file() or _receipt(picture.ref).is_file()

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        if not _is_ref(picture.ref):
            raise PictureError("picture_missing", "This is not a video of this source.")
        target = _file(picture.ref)
        if not target.is_file():
            model = next(m for m in MODELS if picture.ref.startswith(f"{m.service}-"))
            try:
                key = _key(model)
            except config.SecretStorageError as exc:
                raise PictureError("keyring_unavailable", str(exc), final=True) from exc
            if not key:
                raise PictureError("ai_video_no_key", "There is no key.", final=True)
            folder().mkdir(parents=True, exist_ok=True)
            # Before paying: a video that cannot be kept is money thrown away.
            if disk.missing(folder(), MAX_VIDEO):
                raise PictureError("disk_full", "There is not enough disk space.", final=True)
            if is_unsuitable(wish.text):
                raise PictureError("picture_refused", "The app does not ask for this.")
            if to.cancelled():
                raise ffmpeg.Cancelled("Cancelled.")
            _make(model, key, wish, picture.ref, to)
        with contextlib.suppress(OSError):
            target.touch()  # when it was used last
        to.progress(1.0)
        return target


def _is_ref(ref: str) -> bool:
    return re.fullmatch(r"gemini-\d{1,3}-[0-9a-f]{24}", ref) is not None


def _file(ref: str) -> Path:
    return folder() / f"{ref}.mp4"


def _receipt(ref: str) -> Path:
    """Where the service keeps a video that was paid for and did not arrive yet."""
    return folder() / f"{ref}.json"


def _make(model: VideoModel, key: str, wish: Wish, ref: str, to: Fetch) -> None:
    receipt, target = _receipt(ref), _file(ref)
    address = None
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        address = str(json.loads(receipt.read_text(encoding="utf-8"))["address"])
    if address is None:
        video = _ask_gemini(model, key, prompt_for(wish), seconds_for(model, wish.duration_s))
        if data := video.get("data"):
            _keep(data, target)
            return
        address = str(video.get("uri") or "")
        files.write_text(receipt, json.dumps({"address": address}))
    try:
        _wait(address, key, to)
        download(address, (API_HOST,), target, to, headers={"x-goog-api-key": key}, moves=True)
        footage.check(target)
    except ImportFailed as exc:
        target.unlink(missing_ok=True)
        receipt.unlink(missing_ok=True)
        raise PictureError("ai_bad_answer", "The answer is not a video.") from exc
    except PictureError as exc:
        if exc.code == "picture_missing":
            receipt.unlink(missing_ok=True)  # the service has thrown it away
        raise
    receipt.unlink(missing_ok=True)


def _keep(data: Any, target: Path) -> None:
    try:
        content = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError, TypeError) as exc:
        raise PictureError("ai_bad_answer", "There is no video in the answer.") from exc
    with files.atomic_path(target) as partial:
        partial.write_bytes(content)
    try:
        footage.check(target)
    except ImportFailed as exc:
        target.unlink(missing_ok=True)
        raise PictureError("ai_bad_answer", "The answer is not a video.") from exc


def _ask_gemini(model: VideoModel, key: str, prompt: str, seconds: int) -> dict[str, Any]:
    """The video in the answer: with ``data``, or with the ``uri`` of a file."""
    answer = post_json(
        f"{config.DEFAULT_ADDRESSES['gemini']}/v1beta/interactions",
        {
            "model": model.model,
            "input": [{"type": "text", "text": prompt}],
            "response_format": {
                "type": "video",
                "aspect_ratio": "9:16",
                "resolution": model.resolution,
                "duration": f"{seconds}s",
                "delivery": "uri",
            },
        },
        headers={"x-goog-api-key": key, "Api-Revision": "2026-05-20"},
        timeout_s=900,
    )
    try:
        steps = answer.get("steps") or (answer.get("interaction") or {}).get("steps") or []
        videos = [
            block
            for step in steps
            for block in step.get("content") or []
            if block.get("type") == "video" and (block.get("data") or block.get("uri"))
        ]
    except AttributeError as exc:
        raise PictureError("ai_bad_answer", "The answer cannot be read.") from exc
    if not videos:
        # Google says no by leaving the video out.
        raise PictureError("picture_refused", "The service made no video of this.")
    found: dict[str, Any] = videos[-1]
    return found


def _wait(address: str, key: str, to: Fetch) -> None:
    """A file is not always ready when the answer comes."""
    match = re.match(rf"https://{re.escape(API_HOST)}/v1beta/files/([\w-]+)", address)
    if not match:
        raise PictureError("ai_bad_answer", "The video is at an unknown address.")
    until = time.monotonic() + READY_S
    while True:
        about = get_json(
            f"https://{API_HOST}/v1beta/files/{match[1]}",
            params={},
            headers={"x-goog-api-key": key},
            ai=True,
        )
        state = about.get("state") if isinstance(about, dict) else None
        if state == "ACTIVE":
            return
        if state == "FAILED":
            raise PictureError("picture_missing", "The service could not make the video.")
        if time.monotonic() > until:
            raise PictureError("ai_unreachable", "The video is not ready yet.")
        if to.cancelled():
            raise ffmpeg.Cancelled("Cancelled.")
        time.sleep(POLL_S)


def prompt_for(wish: Wish) -> str:
    """The same person and light in every scene, so it looks like one video."""
    seen = " ".join(
        w for w in without_names(wish.text).split() if re.sub(r"\W", "", w.lower()) not in BRANDS
    )
    look = wish.look.words if wish.look else ""
    return " ".join(
        [
            f"Realistic vertical video for a short ad or explanation, one shot: {seen}.",
            f"When a main person is in it, it is {person_for(wish.seed)}.",
            f"Light: {look or light_for(wish.seed)}. Filmed with a steady camera, natural"
            " colours, shallow depth of field.",
            "All people are made-up adults and nobody looks like somebody famous. No text, no"
            " letters, no logos, no brands. Nobody speaks. No music. The important part is in the"
            " upper two thirds.",
        ]
    )


def clean_up() -> None:
    files.remove_temporary(folder())
    now = time.time()
    for file in folder().glob("*"):
        with contextlib.suppress(OSError):
            if now - file.stat().st_mtime > KEEP_S:
                file.unlink()
