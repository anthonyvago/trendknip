"""Which part of the picture a clip shows, for every framing mode and ratio.

The one place that turns a clip and its framing into a :class:`CropPath`. The analysis,
the preview, and the export all come here, so they always agree.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, Protocol

from .. import paths
from ..db.models import Clip, Framing, Job, Source
from . import editing, ffmpeg
from .framing_turns import Urgency, gave_up, noting, turns
from .reframe import CropPath, FaceDetectionUnavailable, build_crop_path
from .reframe.croppath import CropKeyframe, CropSegment, Strategy, centre_crop, target_crop_size
from .transcript import Transcript

log = logging.getLogger(__name__)

Ratio = Literal["9:16", "1:1", "16:9"]

#: Pixels of the exported video per ratio.
RATIOS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "16:9": (1920, 1080),
}

#: Raise this when the automatic framing changes, so old results are not reused.
AUTO_VERSION = 3
#: Results of these versions stay for a clip that has one, until its user asks again.
OLD_AUTO_VERSIONS = (2,)

#: The faces could not be looked for, so the frame is in the centre.
FACES_UNAVAILABLE = "faces_unavailable"
#: The app stopped twice while it looked for them in this clip.
FRAMING_FAILED = "framing_failed"


class Workspace(Protocol):
    @property
    def root(self) -> Path: ...


def crop_path_for(
    clip: Clip,
    source: Source,
    transcript: Transcript | None,
    *,
    ratio: str,
    framing: Framing,
    workspace: Workspace,
    cancelled: Callable[[], bool] | None = None,
    urgency: Urgency = Urgency.EXPORT,
) -> CropPath:
    """The crop path for the current range of a clip.

    A source without a picture gives a path without segments. When automatic framing is
    not possible the path is a centred one with a ``warning``. Raises
    :class:`ffmpeg.Cancelled` when ``cancelled`` returns True.
    """
    if not source.has_video or not source.width or not source.height:
        return CropPath(source_width=0, source_height=0)

    size = (source.width, source.height)
    if framing.mode == "auto":
        return _auto(clip, source, transcript, size, ratio, workspace, cancelled, urgency)
    if framing.mode == "fit":
        return _single(size, clip.duration_s, size, (0.0, 0.0), fit=True)
    if framing.mode == "center":
        return _centred(size, clip.duration_s, ratio)

    width, height = target_crop_size(*size, *RATIOS[ratio])
    position = (framing.x * (size[0] - width), framing.y * (size[1] - height))
    return _single(size, clip.duration_s, (width, height), position)


def framing_used(wanted: Framing, path: CropPath) -> Framing:
    """What an export with this path really shows, so it can be recognised as outdated.

    An automatic export without face detection is a centred one. Once faces can be found,
    exporting again gives something better.
    """
    return Framing("center") if path.warning else wanted


def _centred(size: tuple[int, int], duration_s: float, ratio: str) -> CropPath:
    aspect_w, aspect_h = RATIOS[ratio]
    return centre_crop(*size, duration_s, aspect_w=aspect_w, aspect_h=aspect_h)


def _single(
    source_size: tuple[int, int],
    duration_s: float,
    window: tuple[int, int],
    position: tuple[float, float],
    *,
    fit: bool = False,
) -> CropPath:
    segment = CropSegment(
        start_s=0.0,
        end_s=duration_s,
        width=window[0],
        height=window[1],
        keyframes=[CropKeyframe(0.0, *position)],
        strategy=Strategy.GENERAL,
        fit=fit,
    )
    return CropPath(source_width=source_size[0], source_height=source_size[1], segments=[segment])


def _auto(
    clip: Clip,
    source: Source,
    transcript: Transcript | None,
    size: tuple[int, int],
    ratio: str,
    workspace: Workspace,
    cancelled: Callable[[], bool] | None,
    urgency: Urgency,
) -> CropPath:
    cache = _cache_file(clip, source, ratio, workspace)
    for version in (AUTO_VERSION, *OLD_AUTO_VERSIONS):
        if (cached := _load(_cache_file(clip, source, ratio, workspace, version))) is not None:
            return cached

    # Also makes a second request for the same clip wait for the first result.
    with turns.take(cache.stem, urgency, cancelled or (lambda: False)) as stopped:
        if (cached := _load(cache)) is not None:
            return cached
        if gave_up(cache):
            return replace(_centred(size, clip.duration_s, ratio), warning=FRAMING_FAILED)
        try:
            with noting(cache):
                path = build_crop_path(
                    Path(source.path),
                    start_s=clip.start_s,
                    end_s=clip.end_s,
                    source_size=size,
                    aspect=RATIOS[ratio],
                    transcript=transcript,
                    cancelled=stopped,
                )
        except (FaceDetectionUnavailable, ffmpeg.FFmpegError) as exc:
            # Not cached: it works once the model is there.
            log.warning("No automatic framing (%s); using the centre.", type(exc).__name__)
            return replace(_centred(size, clip.duration_s, ratio), warning=FACES_UNAVAILABLE)
        try:
            path.save(cache)
        except OSError as exc:
            # Mostly a full disk. The result is fine, it only has to be made again.
            log.warning("The framing could not be kept: %s", exc)
        return path


def has_crop_path(clip: Clip, source: Source, job: Job) -> bool:
    """Whether showing or exporting this clip needs no looking for faces anymore."""
    if not source.has_video or not source.width or not source.height:
        return True
    edit = editing.edit_for(clip, job)
    if edit.framing.mode != "auto":
        return True
    workspace = _JobFolder(paths.job_work_dir(clip.job_id))
    return _cache_file(clip, source, edit.ratio, workspace).exists()


@dataclass(frozen=True)
class _JobFolder:
    root: Path


def frame_again(clip: Clip, workspace: Workspace) -> None:
    """Forget the automatic framing, so it is made again the next time it is needed."""
    for file in (workspace.root / "crops").glob(f"{clip.id}-*.json"):
        file.unlink(missing_ok=True)


def _cache_file(
    clip: Clip, source: Source, ratio: str, workspace: Workspace, version: int = AUTO_VERSION
) -> Path:
    """The name covers everything the result depends on, so a trim never reuses an old path."""
    key = [version, source.id, source.size_bytes, ratio, clip.start_s, clip.end_s]
    digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]
    return workspace.root / "crops" / f"{clip.id}-{digest}.json"


def _load(file: Path) -> CropPath | None:
    try:
        return CropPath.load(file)
    except (OSError, ValueError, KeyError, TypeError):
        return None
