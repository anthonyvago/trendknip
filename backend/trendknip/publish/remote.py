"""Taking over the state of a post in Postiz."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..db import publish_store
from ..db.publish_store import Publication, Status
from .client import RemotePost

_STATUS: dict[str, Status] = {
    "DRAFT": "draft",
    "QUEUE": "scheduled",
    "PUBLISHED": "published",
    "ERROR": "failed",
}

#: Texts of Postiz that leave open whether the post is online. The second one is
#: also used when the connection to the account was lost after the platform had
#: accepted the post.
_UNCONFIRMED = ("couldn't confirm", "needs to be reconnected")


def _may_be_online(error: str | None) -> bool:
    """Whether a post in the state ERROR can be online all the same.

    Postiz only gives a text when it knows what went wrong.
    """
    text = (error or "").replace("’", "'").strip()
    return not text or any(phrase in text for phrase in _UNCONFIRMED)


def adopt(publication: Publication, post: RemotePost) -> None:
    """Store the state of the post that belongs to this publication."""
    values: dict[str, Any] = {
        "status": _STATUS[post.state],
        "remote_post_id": post.id,
        "remote_url": post.releaseURL if _is_web_address(post.releaseURL) else None,
        "error_code": None,
        "error": None,
        "retry_at": None,
        "failed_at": None,
    }
    if post.state == "ERROR":
        values["error_code"] = (
            "unknown_outcome" if _may_be_online(post.error) else "platform_failed"
        )
        values["error"] = (post.error or "")[:500]
        values["failed_at"] = _stored(post.publishDate)
    planned_in_postiz = publication.mode == "draft" and post.state != "DRAFT"
    if publication.scheduled_at is not None or planned_in_postiz:
        # The user can move a post in Postiz, and plan a draft there.
        values["scheduled_at"] = _stored(post.publishDate)
    publish_store.update(publication.id, **values)


def _is_web_address(url: str | None) -> bool:
    return url is not None and url.startswith(("https://", "http://"))


def _stored(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds")
