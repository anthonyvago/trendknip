"""Keeping publications up to date with what happens in Postiz."""

from __future__ import annotations

from contextlib import suppress

from ..db import publish_store
from ..db.models import utcnow
from ..db.publish_store import Publication
from .client import PostizClient, RemotePost
from .errors import PublishError
from .matching import fetch_posts, find
from .remote import adopt
from .sender import sender


def refresh(client: PostizClient) -> None:
    """Bring every publication that can still change up to date with Postiz."""
    everything = publish_store.list_all()
    channels = {channel.id for channel in client.channels()}
    # Postiz hides the posts of a removed channel, so those would look deleted.
    open_ones = [
        p
        for p in everything
        if p.integration_id in channels
        and p.status != "published"
        and (p.remote_post_id is not None or p.outcome_unknown)
    ]
    if not open_ones:
        return

    posts = fetch_posts(client, open_ones)
    claimed = {p.remote_post_id for p in everything if p.remote_post_id is not None}
    for publication in open_ones:
        with sender.lock:
            # Asking Postiz took a while. What changed since then knows better.
            unchanged = publish_store.get(publication.id) == publication
            if unchanged and not sender.is_active(publication.id):
                _update(publication, posts, claimed)


def _update(publication: Publication, posts: list[RemotePost], claimed: set[str]) -> None:
    if publication.remote_post_id is None:
        with suppress(PublishError):
            post = find(publication, posts, claimed)
            if post is not None:
                adopt(publication, post)
        return

    post = next((p for p in posts if p.id == publication.remote_post_id), None)
    if post is not None:
        adopt(publication, post)
    elif publication.error_code != "remote_missing":
        publish_store.update(
            publication.id,
            status="failed",
            error_code="remote_missing",
            error="The post is no longer in Postiz.",
            failed_at=utcnow(),
        )
