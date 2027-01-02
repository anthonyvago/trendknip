"""The fixed styles, and what the example pictures of every style show."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .. import files, paths
from ..db import styles_store
from ..pipeline import ffmpeg

#: What the model is told. The interface has the names and its own examples.
FIXED: dict[str, str] = {
    "animation": (
        "2D animated cartoon, hand-drawn look, clean bold outlines, flat bright colours, "
        "simple shapes, cel shading, expressive friendly characters, simple painted background"
    ),
    "blocks": (
        "3D game world built from simple blocks, characters with square heads and blocky bodies "
        "like plastic toys, hard edges, bright saturated colours, smooth plastic surfaces, "
        "clear daylight, blue sky"
    ),
    "nineties": (
        "photorealistic live-action footage, 1990s fashion magazine editorial shot on 35mm "
        "analogue film, heavy visible film grain, romantic and intimate mood, soft golden light, "
        "gentle glow around highlights, warm muted colours, slightly faded blacks, shallow depth "
        "of field, elegant minimalist nineties clothing, slow dreamy camera movement"
    ),
    "modern": (
        "photorealistic live-action footage of real life, present day, sharp natural detail, "
        "realistic skin and materials, natural light, true colours, shallow depth of field, "
        "high-end camera, slow smooth camera movement"
    ),
}

#: The same for every style, so they can be compared.
SUBJECTS = (
    "A cheerful young person stands in the middle of the picture and waves at the camera.",
    "A street with shops and houses, and one car driving by.",
    "A fox stands in the snow in front of pine trees.",
)

PICTURE_SIZE = 560


@dataclass(frozen=True)
class Style:
    id: str
    look: str


def find(style_id: str) -> Style | None:
    if look := FIXED.get(style_id):
        return Style(style_id, look)
    own = styles_store.get(style_id)
    return Style(own.id, own.look) if own else None


# --------------------------------------------------------------------------
# Pictures that the user's own model made
# --------------------------------------------------------------------------


def folder(style_id: str) -> Path:
    """Only for an id that :func:`find` knows."""
    return paths.root() / "video_styles" / style_id


def pictures(style_id: str) -> list[Path]:
    return sorted(folder(style_id).glob("*.jpg"))


def keep_pictures(style_id: str, batch: str, found: list[Path]) -> None:
    """Replace the pictures of a style. ``batch`` makes the names new, so none is shown from a
    cache. Saving them again leaves out the texts that ComfyUI wrote in them."""
    target = folder(style_id)
    for number, picture in enumerate(found, start=1):
        with files.atomic_path(target / f"{batch}-{number}.jpg") as temporary:
            scale = f"scale={PICTURE_SIZE}:{PICTURE_SIZE}:flags=lanczos,format=yuvj420p"
            ffmpeg.run(
                [
                    *("-f", "png_pipe", "-i", str(picture), "-frames:v", "1"),
                    *("-vf", scale, "-q:v", "3", "-map_metadata", "-1", str(temporary)),
                ]
            )
    for old in pictures(style_id):
        if not old.name.startswith(f"{batch}-"):
            old.unlink(missing_ok=True)


def remove_pictures(style_id: str) -> None:
    files.remove_folder(folder(style_id))
