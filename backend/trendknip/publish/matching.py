"""Finding out whether a publication already exists in Postiz.

Creating a post has no protection against duplicates in the API of Postiz, and
when the connection drops during that call nobody told us how it ended. So we look
for the post before ever creating it a second time (SPECIFICATION.md, 9.5).
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from typing import Any

from ..db.publish_store import Publication
from .client import MARKER, PostizClient, RemotePost
from .errors import PublishError

#: A request that was cut off can still be running on the server. Only after this
#: time does "not in the list" mean that the post will not appear any more.
SETTLE_S = 120

#: Wide, because the user can move a post to another date in Postiz. The clock of
#: the server can differ, but nothing can be older than the publication itself.
_BEFORE = timedelta(days=2)
_AFTER = timedelta(days=400)

#: A post without a planned time gets the time of the attempt, by the clock of the
#: server and rounded to minutes.
_CLOCK_GAP = timedelta(minutes=5)


def fetch_posts(client: PostizClient, publications: list[Publication]) -> list[RemotePost]:
    """The posts in Postiz from before these publications were made until far ahead.

    A repeating post is listed once per repetition. Only the first one counts.
    """
    now = datetime.now(UTC)
    moments = [
        datetime.fromisoformat(moment)
        for p in publications
        for moment in (p.created_at, p.scheduled_at)
        if moment is not None
    ]
    posts: dict[str, RemotePost] = {}
    for post in client.posts(min([now, *moments]) - _BEFORE, max([now, *moments]) + _AFTER):
        known = posts.setdefault(post.id, post)
        if post.publishDate < known.publishDate:
            posts[post.id] = post
    return list(posts.values())


def is_ours(post: RemotePost, publication: Publication) -> bool | None:
    """Whether this post was made for this publication. None means: cannot tell."""
    if post.integration.id != publication.integration_id:
        return False

    marker = _settings(post).get(MARKER)
    if marker is not None:
        return bool(marker == publication.id)
    # Editing a post in Postiz can remove our marker, but not the uploaded file.
    if post.attachments is not None:
        return any(item.id == publication.media_id for item in post.attachments)

    # An older server that returns neither. Only the text is left to compare.
    if _plain(post.content) != _plain(html.escape(publication.content, quote=False)):
        return False
    expected = publication.scheduled_at or publication.create_started_at
    if expected is None:
        return None
    gap = abs(post.publishDate - datetime.fromisoformat(expected))
    return True if gap <= _CLOCK_GAP else None


def find(
    publication: Publication, posts: list[RemotePost], claimed: Collection[str]
) -> RemotePost | None:
    """The post of a publication, or None when it certainly does not exist.

    ``claimed`` holds the IDs of posts that belong to other publications. Raises
    ``unknown_outcome`` when it cannot be determined.
    """
    doubt = False
    for post in posts:
        if post.id in claimed:
            continue
        ours = is_ours(post, publication)
        if ours:
            return post
        doubt = doubt or ours is None

    if doubt or not _settled(publication):
        raise PublishError(
            "unknown_outcome", "Could not determine whether the post exists.", uncertain=True
        )
    return None


def look_up(
    client: PostizClient, publication: Publication, claimed: Collection[str]
) -> RemotePost | None:
    """Ask Postiz for the post of a publication. None: it certainly does not exist."""
    posts = fetch_posts(client, [publication])
    if publication.remote_post_id is None:
        post = find(publication, posts, claimed)
    else:
        post = next((p for p in posts if p.id == publication.remote_post_id), None)
    if post is None and publication.integration_id not in {c.id for c in client.channels()}:
        # Postiz hides the posts of a removed channel. This also happens when the
        # user filled in the key of another account.
        raise PublishError(
            "unknown_outcome", "The channel is not in this Postiz account.", uncertain=True
        )
    return post


def _settled(publication: Publication) -> bool:
    if publication.create_started_at is None:
        return True
    started = datetime.fromisoformat(publication.create_started_at)
    return datetime.now(UTC) - started >= timedelta(seconds=SETTLE_S)


def _settings(post: RemotePost) -> dict[str, Any]:
    value = post.settings
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _plain(content: str) -> str:
    """Text without markup and white space, which servers may rewrite."""
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]*>", "", content)))
