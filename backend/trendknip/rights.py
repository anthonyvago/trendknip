"""What has to be settled before an analysis may start (SPECIFICATION.md, 3.3 and 7.2).

The interface asks the same questions, but these checks decide.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from . import config, disk, paths
from .db import feed_store, links_store, rights_store
from .db.links_store import Link
from .db.models import Source, new_id
from .db.rights_store import Basis, Contribution, Rights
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
class KnownVideo:
    """What YouTube or another website told about a video."""

    url: str
    title: str
    channel: str | None
    duration_s: float
    video_id: str | None
    #: For the credit, such as "CC BY". None when it is not Creative Commons.
    license: str | None


@dataclass(frozen=True)
class Estimate:
    #: None when the website does not say.
    duration_s: float | None
    estimated_bytes: int | None
    free_bytes: int
    needs_confirmation: bool


# --------------------------------------------------------------------------
# The choice
# --------------------------------------------------------------------------


def choose(
    source: Source,
    basis: Basis,
    note: str | None = None,
    attribution: str | None = None,
    contribution: list[Contribution] | None = None,
) -> Rights:
    """Check and store the choice for an existing source.

    None leaves a text or answer as it was, as long as the basis stays the same.
    """
    video = known_video(source.url, source.video_id)
    if video and not video.license and source.file_state == "present":
        # The licence at the moment of the download counts, also when it changed since.
        video = None
    rights = _checked(basis, note, attribution, contribution, video, rights_store.get(source.id))
    rights_store.save(source.id, rights)
    return rights


def source_for_video(
    video_id: str,
    basis: Basis,
    note: str | None = None,
    contribution: list[Contribution] | None = None,
) -> Source:
    """Create or reuse the source of a feed video, with the rights choice."""
    video = _from_feed(video_id)
    if video is None:
        raise RightsError("video_not_found", "This video is no longer in the feed.")
    return _source_for(video, basis, note, contribution)


def source_for_link(
    link_id: str,
    basis: Basis,
    note: str | None = None,
    contribution: list[Contribution] | None = None,
) -> Source:
    """The same for a link the user pasted and looked up."""
    link = links_store.get(link_id)
    video = known_video(link.url, link.video_id) if link else None
    if video is None:
        raise RightsError("link_expired", "Look up this link again.")
    return _source_for(video, basis, note, contribution)


def _source_for(
    video: KnownVideo, basis: Basis, note: str | None, contribution: list[Contribution] | None
) -> Source:
    existing = rights_store.find_by_url(video.url)
    earlier = rights_store.get(existing.id) if existing else None
    rights = _checked(basis, note, None, contribution, video, earlier)
    source = rights_store.find_or_create(
        Source(
            id=new_id(),
            # Also for another website, which has no video_id: the database only
            # tells what comes from the internet from what the user added.
            type="youtube",
            path="",
            title=video.title,
            url=video.url,
            channel=video.channel,
            duration_s=video.duration_s,
            video_id=video.video_id,
            file_state="pending",
        )
    )
    rights_store.save(source.id, rights)
    return source


def known_video(url: str | None, video_id: str | None) -> KnownVideo | None:
    """The feed comes first, because it has the answer of YouTube itself."""
    if video_id and (video := _from_feed(video_id)):
        return video
    link = links_store.find(url) if url else None
    return _from_link(link) if link else None


def _from_feed(video_id: str) -> KnownVideo | None:
    video = feed_store.get_video(video_id)
    if video is None:
        return None
    return KnownVideo(
        url=video_url(video_id),
        title=video.title,
        channel=video.channel_title,
        duration_s=video.duration_s or 0,
        video_id=video_id,
        license="CC BY" if video.license == CREATIVE_COMMONS else None,
    )


def _from_link(link: Link) -> KnownVideo | None:
    if link.title is None:  # the feed knew this video, and forgot it since
        return None
    return KnownVideo(
        url=link.url,
        title=link.title,
        channel=link.channel,
        duration_s=link.duration_s or 0,
        video_id=link.video_id,
        license=link.license,
    )


def _checked(
    basis: Basis,
    note: str | None,
    attribution: str | None,
    contribution: list[Contribution] | None,
    video: KnownVideo | None,
    earlier: Rights | None,
) -> Rights:
    same = earlier if earlier and earlier.basis == basis else None
    note = (note if note is not None else same.note if same else "").strip()
    if attribution is None:
        attribution = same.attribution if same else ""
    if basis == "permission" and not note:
        raise RightsError("note_required", "Describe the permission of the maker.")
    if basis == "creative_commons":
        if video is not None and video.license:
            attribution = _attribution(video)
        elif video is None and same is not None:
            # Details are forgotten within 30 days. A valid choice stays valid.
            attribution = same.attribution
        else:
            raise RightsError("license_not_cc", "The website reports no Creative Commons licence.")
    if contribution is None and same:
        contribution = same.contribution
    return Rights(
        basis=basis,
        note=note,
        attribution=_one_line(attribution),
        # A question about videos of others only.
        contribution=None if basis == "own" else contribution,
    )


def _one_line(attribution: str) -> str:
    """Without < and >, which YouTube refuses. The credit has to be the same everywhere."""
    return " ".join(attribution.translate({ord("<"): None, ord(">"): None}).split())


def credit_for(video: KnownVideo | None) -> str | None:
    """The credit as it is stored when the user chooses Creative Commons."""
    return _one_line(_attribution(video)) if video and video.license else None


def depends_on_website_licence(source: Source) -> bool:
    """Whether the page has to show the licence again, right before the download.

    For a video of the feed, the answer of YouTube itself counts and has its own check.
    """
    chosen = rights_store.get(source.id)
    if chosen is None or chosen.basis != "creative_commons":
        return False
    if source.video_id is None:
        return True
    link = links_store.find(source.url) if source.url else None
    return bool(link and link.license and _from_feed(source.video_id) is None)


def _attribution(video: KnownVideo) -> str:
    parts = (f'"{video.title}"', video.channel, video.url, video.license)
    return " | ".join(part for part in parts if part)


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


# --------------------------------------------------------------------------
# The start of an analysis
# --------------------------------------------------------------------------


def estimate_source(source: Source) -> Estimate:
    if source.file_state == "present":
        return _estimate(source.duration_s, 0, confirmed=True)
    link = links_store.find(source.url) if source.url else None
    return _estimate(
        source.duration_s,
        link.estimated_bytes if link else None,
        confirmed=rights_store.is_large_confirmed(source.id),
    )


def estimate_video(video_id: str) -> Estimate:
    video = _from_feed(video_id)
    if video is None:
        raise RightsError("video_not_found", "This video is no longer in the feed.")
    return _estimate(video.duration_s)


def _estimate(duration_s: float, size: int | None = None, *, confirmed: bool = False) -> Estimate:
    """Calculated here without asking YouTube, so it may be shown before any click."""
    if size is None:
        size = int(duration_s * NOMINAL_BYTES_PER_S) or None
    return Estimate(
        duration_s=duration_s or None,
        estimated_bytes=size,
        free_bytes=disk.free(paths.ensure_layout()),
        needs_confirmation=not confirmed
        and (duration_s > LARGE_DURATION_S or (size or 0) > LARGE_BYTES),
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

    When the details of the video are forgotten, the earlier answer counts.
    """
    chosen = rights_store.get(source.id)
    video = known_video(source.url, source.video_id)
    if (
        chosen is not None
        and chosen.basis == "creative_commons"
        and video is not None
        and not video.license
    ):
        raise RightsError("license_not_cc", "The website now reports another licence.")


def check_download(source: Source) -> None:
    """Raise unless this source may be downloaded."""
    check_rights(source)
    _check_licence_still_holds(source)
    if not source.url or not youtube_import_enabled():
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
    # Picture and sound exist twice while they are merged.
    if space := disk.missing(paths.ensure_layout(), 2 * (estimate.estimated_bytes or 0)):
        details = asdict(estimate) | asdict(space)
        raise RightsError("disk_full", "Not enough free disk space.", details)
    if estimate.needs_confirmation:
        raise RightsError("confirm_large", "This is a large video.", asdict(estimate))
