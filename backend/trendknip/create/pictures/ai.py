"""Pictures made by an AI, with the user's own key. This costs the user money.

The core shows the estimate and asks first. A picture that was paid for is kept, so making
a video again does not pay for it twice.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import hashlib
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ... import config, disk, files, paths
from ...pipeline import ffmpeg
from ..look import Character
from ..model import Cost, CostItem, Picture
from .base import Fetch, PictureError, SourceState, Wish
from .person import light_for, person_for, without_names
from .stock import BRANDS
from .web import post_json

Service = Literal["openai", "gemini"]

#: When the prices below were looked up. The sources are in docs/DECISIONS.md.
PRICES_FROM = "2026-12-31"


@dataclass(frozen=True)
class ImageModel:
    service: Service
    name: str
    model: str
    #: US dollars for one upright picture.
    price: float


#: One per service: good enough for a picture that is shown for some seconds. The first
#: one with a key is used, unless the user chose.
MODELS: dict[Service, ImageModel] = {
    "openai": ImageModel("openai", "OpenAI", "gpt-image-2.5-flare", 0.011),
    "gemini": ImageModel("gemini", "Google", "gemini-3.1-flash-lite-image", 0.034),
}
#: Multiples of 16, exactly 9:16.
OPENAI_SIZE = "864x1536"
MAX_IMAGE = 25_000_000
IMAGE_FORMATS = ("jpeg_pipe", "png_pipe", "webp_pipe", "image2")
#: A paid picture stays for as long as somebody may still make the video again.
KEEP_S = 180 * 24 * 3600

STYLE = "colourful 3D illustration in a friendly blocky toy style, soft light, clear shapes"


def folder() -> Path:
    return paths.root() / "ai-pictures"


def _key(service: Service) -> str | None:
    """Only for the service itself. Another address behind the same name may do anything."""
    address = config.load().address_for(service)
    if address != config.DEFAULT_ADDRESSES[service]:
        return None
    return config.get_secret(service, address)


def available() -> list[ImageModel]:
    """The services the user has a key for."""
    return [model for service, model in MODELS.items() if _key(service)]


def chosen() -> ImageModel | None:
    models = available()
    wanted = config.load().create.image_service
    return next((m for m in models if m.service == wanted), models[0] if models else None)


class AiImage:
    id = "ai_image"
    kind: Literal["image", "video", "both"] = "image"

    def state(self) -> SourceState:
        try:
            ready = chosen() is not None
            code = None if ready else "ai_image_no_key"
        except config.SecretStorageError:
            ready, code = False, "keyring_unavailable"
        return SourceState(ready, code, needs_key=True, costs=True, online=True, synthetic=True)

    def estimate(self, wishes: Sequence[Wish]) -> Cost | None:
        model = chosen()
        if model is None or not wishes:
            return None
        amount = round(model.price * len(wishes), 3)
        item = CostItem(source=self.id, count=len(wishes), amount=amount)
        return Cost(currency="USD", amount=amount, items=[item])

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        """Decides what to ask. Nothing is sent or paid here."""
        model = chosen()
        if model is None or not wish.text.strip():
            return None
        taken = {picture.ref for picture in used if picture.source == self.id}
        prompt = prompt_for(wish)
        variant = 0
        while (ref := _ref(model, prompt, variant)) in taken:
            variant += 1
        credit = f"Pictures made with AI ({model.name})"
        return Picture(source=self.id, ref=ref, kind="image", credit=credit)

    def fetch(self, picture: Picture, wish: Wish, to: Fetch) -> Path:
        service, _, digest = picture.ref.partition("-")
        if service not in MODELS or not re.fullmatch(r"\d{1,3}-[0-9a-f]{24}", digest):
            raise PictureError("picture_missing", "This is not a picture of this source.")
        target = folder() / f"{picture.ref}.jpg"
        if not target.is_file():
            self._make(MODELS[service], prompt_for(wish), target, to)
        with contextlib.suppress(OSError):
            target.touch()  # when it was used last
        to.progress(1.0)
        return target

    def _make(self, model: ImageModel, prompt: str, target: Path, to: Fetch) -> None:
        folder().mkdir(parents=True, exist_ok=True)
        # Before paying: a picture that cannot be kept is money thrown away.
        if disk.missing(folder(), MAX_IMAGE):
            raise PictureError("disk_full", "There is not enough free disk space.", final=True)
        if to.cancelled():
            raise ffmpeg.Cancelled("Cancelled.")
        try:
            key = _key(model.service)
        except config.SecretStorageError as exc:
            raise PictureError("keyring_unavailable", str(exc), final=True) from exc
        if not key:
            raise PictureError("ai_image_no_key", "There is no key.", final=True)
        ask = _ask_openai if model.service == "openai" else _ask_gemini
        try:
            data = base64.b64decode(ask(model, key, prompt), validate=True)
        except (binascii.Error, ValueError, TypeError, KeyError, IndexError) as exc:
            raise PictureError("ai_bad_answer", "There is no picture in the answer.") from exc
        with files.atomic_path(target) as partial:
            partial.write_bytes(data)
            try:
                info = ffmpeg.probe(partial, formats=IMAGE_FORMATS)
            except ffmpeg.FFmpegError as exc:
                raise PictureError("ai_bad_answer", "The answer is not a picture.") from exc
            if not (info.width and info.height):
                raise PictureError("ai_bad_answer", "The picture has no size.")


def _ref(model: ImageModel, prompt: str, variant: int) -> str:
    digest = hashlib.sha256(f"{model.model}|{prompt}".encode()).hexdigest()[:24]
    return f"{model.service}-{variant}-{digest}"


# --------------------------------------------------------------------------
# What is asked
# --------------------------------------------------------------------------


def prompt_for(wish: Wish) -> str:
    """Only the picture: not what is said, and not the prompt of the user."""
    seen = " ".join(w for w in wish.text.split() if re.sub(r"\W", "", w.lower()) not in BRANDS)
    if wish.real:
        return " ".join(
            [
                f"Realistic upright photo for one scene of a short video: {without_names(seen)}.",
                f"When a main person is in it, it is {person_for(wish.seed)}.",
                f"Light: {light_for(wish.seed)}. Natural colours, shallow depth of field, real"
                " skin and real materials.",
                "All people are made-up adults and nobody looks like somebody famous. No text,"
                " letters, logos, or brands. The important part is in the upper two thirds.",
            ]
        )
    parts = [f"Upright picture for one scene of a made-up story: {seen}."]
    parts.append(f"Style: {(wish.look.words if wish.look else '') or STYLE}.")
    if wish.look:
        palette = wish.look.palette
        colours = ", ".join([palette.sky, palette.horizon, palette.ground, *palette.accents[:3]])
        parts.append(
            f"Colours: {colours}. It is {wish.look.light}, the weather is {wish.look.weather}."
        )
    if wish.cast:
        parts.append(f"The main character: {_described(wish.cast[0])}.")
    parts.append(
        "Suitable for children. No text, letters, logos, or brands. Nobody and nothing that is"
        " known from a game, film, or real life. The important part is in the upper half, and"
        " the lower third is calm."
    )
    return " ".join(parts)


def _described(who: Character) -> str:
    bag = f", a backpack in {who.bag}" if who.bag else ""
    face = "" if who.face in ("plain", "smile") else f", {who.face}"
    head = {"none": "bald", "cap": "a cap", "beanie": "a beanie", "hood": "a hood up"}.get(
        who.head, f"{who.head} hair in {who.hair_colour}"
    )
    return (
        f"skin {who.skin}, {head}{face}, jacket {who.jacket}, trousers {who.trousers},"
        f" shoes {who.shoes}{bag}"
    )


def _ask_openai(model: ImageModel, key: str, prompt: str) -> Any:
    answer = post_json(
        f"{config.DEFAULT_ADDRESSES['openai']}/images/generations",
        {
            "model": model.model,
            "prompt": prompt,
            "size": OPENAI_SIZE,
            "quality": "medium",
            "output_format": "jpeg",
            "output_compression": 92,
            "n": 1,
        },
        headers={"Authorization": f"Bearer {key}"},
    )
    return answer["data"][0]["b64_json"]


def _ask_gemini(model: ImageModel, key: str, prompt: str) -> Any:
    answer = post_json(
        f"{config.DEFAULT_ADDRESSES['gemini']}/v1beta/interactions",
        {
            "model": model.model,
            "input": [{"type": "text", "text": prompt}],
            "response_format": {
                "type": "image",
                "mime_type": "image/jpeg",
                "aspect_ratio": "9:16",
                "image_size": "1K",
            },
        },
        headers={"x-goog-api-key": key, "Api-Revision": "2026-05-20"},
    )
    if not isinstance(answer, dict):
        raise ValueError("not an answer")
    steps = answer.get("steps", (answer.get("interaction") or {}).get("steps", []))
    blocks = [b for step in steps for b in step.get("content") or [] if b.get("type") == "image"]
    if not blocks:
        # Google says no by leaving the picture out.
        raise PictureError("picture_refused", "The service made no picture of this.")
    return blocks[-1]["data"]


def clean_up() -> None:
    now = time.time()
    for file in folder().glob("*"):
        with contextlib.suppress(OSError):
            if now - file.stat().st_mtime > KEEP_S or ".part" in file.name:
                file.unlink()
