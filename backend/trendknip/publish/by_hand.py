"""Posting without Postiz: texts to copy, and what the user says they posted."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from ..db import publish_store, store, texts_store
from ..db.models import Clip, Export, new_id
from ..db.publish_store import Publication
from . import suggestions
from .errors import PublishError
from .providers import PROVIDERS

#: In ``Publication.integration_id``: no channel in Postiz.
BY_HAND = ""

#: With the name that belongs in the place of the channel.
PLATFORMS = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "facebook": "Facebook",
    "linkedin": "LinkedIn",
}

#: The clock of the user and ours are the same, but rounding can put "now" a bit later.
_ROUNDING = timedelta(minutes=1)


@dataclass(frozen=True)
class Texts:
    title: str
    #: Everything that goes in the text field: with the attribution and the hashtags.
    content: str
    #: Changed by the user, so not the suggestion.
    edited: bool
    #: Has to be in the text, or empty.
    attribution: str
    title_limit: int | None
    text_limit: int


def texts(clip_id: str, platform: str) -> Texts:
    clip = _clip(clip_id, platform)
    suggestion = suggestions.for_clip(clip, platform)
    title = suggestion.title
    content = "\n\n".join(filter(None, [suggestion.content, " ".join(suggestion.hashtags)]))
    own = texts_store.get(clip_id, platform)
    if own is not None:
        title, content = own
    limits = PROVIDERS[platform]
    return Texts(
        title=title,
        content=content,
        edited=own is not None,
        attribution=suggestion.attribution,
        title_limit=limits.title_limit,
        text_limit=limits.text_limit,
    )


def save_texts(clip_id: str, platform: str, title: str, content: str) -> Texts:
    _clip(clip_id, platform)
    texts_store.save(clip_id, platform, title, content)
    return texts(clip_id, platform)


def forget_texts(clip_id: str, platform: str) -> Texts:
    _clip(clip_id, platform)
    texts_store.forget(clip_id, platform)
    return texts(clip_id, platform)


def record(clip_id: str, platform: str, posted_at: datetime) -> Publication:
    """Remember that the user posted this clip. Nothing is sent."""
    clip = _clip(clip_id, platform)
    if posted_at > datetime.now(UTC) + _ROUNDING:
        raise PublishError("date_in_future", "This moment still has to come.")
    export = _posted_export(clip, posted_at)
    if export is None:
        raise PublishError("not_exported", "The clip has no file yet, so it cannot be online.")
    now = texts(clip_id, platform)
    moment = posted_at.astimezone(UTC).isoformat(timespec="seconds")
    values: dict[str, Any] = {"title": now.title, "content": now.content, "scheduled_at": moment}

    # The same file on the same platform is the same post: the user corrects the date.
    for earlier in publish_store.list_for_clip(clip_id, BY_HAND):
        if (earlier.provider, earlier.export_id) == (platform, export.id):
            publish_store.update(earlier.id, **values)
            return publish_store.get(earlier.id) or earlier

    publication = Publication(
        id=new_id(),
        batch_id=new_id(),
        clip_id=clip_id,
        clip_title=clip.title,
        export_id=export.id,
        integration_id=BY_HAND,
        channel_name=PLATFORMS[platform],
        provider=platform,
        mode="now",
        status="published",
        **values,
    )
    publish_store.create([publication])
    return publication


def _clip(clip_id: str, platform: str) -> Clip:
    if platform not in PLATFORMS:
        raise PublishError("invalid_request", "This platform is not supported.")
    clip = store.get_clip(clip_id)
    if clip is None:
        raise PublishError("not_found", "There is no such clip.")
    return clip


def _posted_export(clip: Clip, posted_at: datetime) -> Export | None:
    """The newest file that existed at that moment, or else the first there was."""
    exports = store.list_exports(clip.id)
    earlier = (e for e in exports if datetime.fromisoformat(e.created_at) <= posted_at + _ROUNDING)
    return next(earlier, exports[-1] if exports else None)
