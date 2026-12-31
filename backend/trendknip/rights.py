"""What has to be settled before an analysis may start (SPECIFICATION.md, 3.3 and 7.2).

The interface asks the same questions, but these checks decide.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from typing import Any

from . import config, paths
from .db import feed_store, rights_store
from .db.feed_store import FeedVideo
from .db.models import Source, new_id
from .db.rights_store import Basis, Rights
from .errors import JobError

LARGE_DURATION_S = 3 * 60 * 60
LARGE_BYTES = 5_000_000_000

#: How the YouTube API writes it.
CREATIVE_COMMONS = "creativeCommon"

#: Typical for 1080p on YouTube. Good enough to show before the user decides;
#: the download itself checks the real size before it starts.
NOMINAL_BYTES_PER_S = 500_000


class RightsError(JobError):
    """An answer to "may this start?" that is not yes.

    ``code`` is explained in docs/API.md and ``details`` goes along with it.
    """

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(code, message)
        self.details = details or {}


@dataclass(frozen=True)
class Estimate:
    duration_s: float
    estimated_bytes: int
    free_bytes: int
    needs_confirmation: bool


# --------------------------------------------------------------------------
# The choice
# --------------------------------------------------------------------------


def choose(
    source: Source, basis: Basis, note: str | None = None, attribution: str | None = None
) -> Rights:
    """Check and store the choice for an existing source.

    None leaves a text as it was, as long as the basis stays the same.
    """
    video = feed_store.get_video(source.video_id) if source.video_id else None
    if video and video.license != CREATIVE_COMMONS and source.file_state == "present":
        # The licence at the moment of the download counts, also when it changed since.
        video = None
    rights = _checked(basis, note, attribution, video, rights_store.get(source.id))
    rights_store.save(source.id, rights)
    return rights


def source_for_video(video_id: str, basis: Basis, note: str | None = None) -> Source:
    """Create or reuse the source of a feed video, with the rights choice."""
    video = _feed_video(video_id)
    existing = rights_store.find_by_video(video_id)
    earlier = rights_store.get(existing.id) if existing else None
    rights = _checked(basis, note, None, video, earlier)
    source = rights_store.find_or_create(
        Source(
            id=new_id(),
            type="youtube",
            path="",
            title=video.title,
            url=video_url(video.video_id),
            channel=video.channel_title,
            duration_s=video.duration_s or 0,
            video_id=video.video_id,
            file_state="pending",
        )
    )
    rights_store.save(source.id, rights)
    return source


def _checked(
    basis: Basis,
    note: str | None,
    attribution: str | None,
    video: FeedVideo | None,
    earlier: Rights | None,
) -> Rights:
    same = earlier if earlier and earlier.basis == basis else None
    note = (note if note is not None else same.note if same else "").strip()
    if attribution is None:
        attribution = same.attribution if same else ""
    if basis == "permission" and not note:
        raise RightsError("note_required", "Describe the permission of the maker.")
    if basis == "creative_commons":
        if video is not None and video.license == CREATIVE_COMMONS:
            attribution = _attribution(video)
        elif video is None and same is not None:
            # The feed forgets a video after 30 days. A valid choice stays valid.
            attribution = same.attribution
        else:
            raise RightsError("license_not_cc", "YouTube reports no Creative Commons licence.")
    return Rights(basis=basis, note=note, attribution=_one_line(attribution))


def _one_line(attribution: str) -> str:
    """Without < and >, which YouTube refuses. The credit has to be the same everywhere."""
    return " ".join(attribution.translate({ord("<"): None, ord(">"): None}).split())


def _attribution(video: FeedVideo) -> str:
    return f'"{video.title}" | {video.channel_title} | {video_url(video.video_id)} | CC BY'


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def _feed_video(video_id: str) -> FeedVideo:
    video = feed_store.get_video(video_id)
    if video is None:
        raise RightsError("video_not_found", "This video is no longer in the feed.")
    return video


# --------------------------------------------------------------------------
# The start of an analysis
# --------------------------------------------------------------------------


def estimate_source(source: Source) -> Estimate:
    present = source.file_state == "present"
    return _estimate(
        source.duration_s,
        bytes_per_s=0 if present else NOMINAL_BYTES_PER_S,
        confirmed=present or rights_store.is_large_confirmed(source.id),
    )


def estimate_video(video_id: str) -> Estimate:
    return _estimate(_feed_video(video_id).duration_s or 0)


def _estimate(
    duration_s: float, *, bytes_per_s: int = NOMINAL_BYTES_PER_S, confirmed: bool = False
) -> Estimate:
    """Calculated here without asking YouTube, so it may be shown before any click."""
    size = int(duration_s * bytes_per_s)
    return Estimate(
        duration_s=duration_s,
        estimated_bytes=size,
        free_bytes=shutil.disk_usage(paths.ensure_layout()).free,
        needs_confirmation=not confirmed and (duration_s > LARGE_DURATION_S or size > LARGE_BYTES),
    )


def youtube_import_enabled() -> bool:
    """Off until the user turned it on after reading the explanation (7.2)."""
    imports = config.load().imports
    return imports.youtube_enabled and imports.youtube_consent_at is not None


def check_rights(source: Source) -> None:
    if rights_store.get(source.id) is None:
        raise RightsError("rights_required", "Choose your right to use this video first.")


def _check_licence_still_holds(source: Source) -> None:
    """The maker can withdraw the licence before we have the video.

    When the feed no longer knows the video, the earlier answer of YouTube counts.
    """
    chosen = rights_store.get(source.id)
    video = feed_store.get_video(source.video_id) if source.video_id else None
    if (
        chosen is not None
        and chosen.basis == "creative_commons"
        and video is not None
        and video.license != CREATIVE_COMMONS
    ):
        raise RightsError("license_not_cc", "YouTube now reports another licence.")


def check_download(source: Source) -> None:
    """Raise unless this source may be downloaded from YouTube."""
    check_rights(source)
    _check_licence_still_holds(source)
    if not source.video_id or not youtube_import_enabled():
        raise RightsError("file_required", "Choose a file for this video first.")


def check_start(source: Source, *, confirm_large: bool = False) -> None:
    """Raise when an analysis of this source may not start."""
    check_rights(source)
    if source.file_state == "present":
        return
    check_download(source)
    if confirm_large:
        rights_store.confirm_large(source.id)
    estimate = estimate_source(source)
    if estimate.free_bytes < estimate.estimated_bytes:
        raise RightsError("disk_full", "Not enough free disk space.", asdict(estimate))
    if estimate.needs_confirmation:
        raise RightsError("confirm_large", "This is a large video.", asdict(estimate))
