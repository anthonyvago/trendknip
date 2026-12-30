"""Placeholder on this branch; the real module comes from the clips part.

Only the function the pipeline calls is here, with the agreed signature.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from ..db.models import Clip, Framing, Source
from .reframe import ReframeConfig, build_crop_path
from .reframe.croppath import CropPath, centre_crop
from .transcript import Transcript


class Workspace(Protocol):
    root: Path


def crop_path_for(
    clip: Clip,
    source: Source,
    transcript: Transcript | None,
    *,
    ratio: str,
    framing: Framing,
    workspace: Workspace,
    cancelled: Callable[[], bool] | None = None,
) -> CropPath:
    width, height = (int(part) for part in ratio.split(":"))
    if not source.has_video:
        return centre_crop(1920, 1080, clip.duration_s, aspect_w=width, aspect_h=height)
    cached = workspace.root / "crops" / f"{clip.id}.json"
    if cached.exists():
        return CropPath.load(cached)
    path = build_crop_path(
        Path(source.path),
        start_s=clip.start_s,
        end_s=clip.end_s,
        transcript=transcript,
        config=ReframeConfig(aspect_w=width, aspect_h=height),
    )
    path.save(cached)
    return path
