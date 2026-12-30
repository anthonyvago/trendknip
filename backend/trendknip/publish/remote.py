"""Taking over the state of a post in Postiz."""

from __future__ import annotations

from datetime import UTC
from typing import Any

from ..db import publish_store
from ..db.publish_store import Publication, Status
from .client import PostizClient, RemotePost
from .errors import PublishError
from .matching import fetch_posts, find

_STATUS: dict[str, Status] = {
    "DRAFT": "draft",
    "QUEUE": "scheduled",
    "PUBLISHED": "published",
    "ERROR": "failed",
}

#: How Postiz words that a platform took the post but never confirmed it. The post
#: may be online, so posting again could double it.
_UNCONFIRMED = "couldn't confirm"


def adopt(publication: Publication, post: RemotePost) -> None:
    """Store the state of the post that belongs to this publication."""
    values: dict[str, Any] = {
        "status": _STATUS[post.state],
        "remote_post_id": post.id,
        "remote_url": post.releaseURL if _is_web_address(post.releaseURL) else None,
        "error_code": None,
        "error": None,
        "retry_at": None,
    }
    if post.state == "ERROR":
        unconfirmed = _UNCONFIRMED in (post.error or "").replace("’", "'")
        values["error_code"] = "unknown_outcome" if unconfirmed else "platform_failed"
        values["error"] = (post.error or "")[:500]
    if publication.scheduled_at is not None:
        # The user can move a post in Postiz.
        values["scheduled_at"] = post.publishDate.astimezone(UTC).isoformat(timespec="seconds")
    publish_store.update(publication.id, **values)


def refresh(client: PostizClient) -> None:
    """Bring every publication that can still change up to date with Postiz."""
    everything = publish_store.list_all()
    channels = {channel.id for channel in client.channels()}
    # Postiz hides the posts of a removed channel, so those would look deleted.
    open_ones = [
        p
        for p in everything
        if p.integration_id in channels
        and not p.sending
        and p.status != "published"
        and (p.remote_post_id is not None or p.outcome_unknown)
    ]
    if not open_ones:
        return

    posts = fetch_posts(client, open_ones)
    by_id = {post.id: post for post in posts}
    claimed = {p.remote_post_id for p in everything if p.remote_post_id is not None}
    for publication in open_ones:
        if publication.remote_post_id is None:
            try:
                post = find(publication, posts, claimed)
            except PublishError:
                continue
            if post is not None:
                adopt(publication, post)
        elif publication.remote_post_id in by_id:
            adopt(publication, by_id[publication.remote_post_id])
        else:
            publish_store.update(
                publication.id,
                status="failed",
                error_code="remote_missing",
                error="The post is no longer in Postiz.",
            )


def _is_web_address(url: str | None) -> bool:
    return url is not None and url.startswith(("https://", "http://"))
