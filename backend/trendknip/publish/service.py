"""What the interface can ask for: publish, retry, remove, and refresh."""

from __future__ import annotations

import threading
from dataclasses import replace

from ..db import publish_store, store
from ..db.models import new_id
from ..db.publish_store import Publication
from . import exports, matching
from .client import PostizClient, RemoteChannel, RemotePost
from .connection import connect
from .errors import PublishError
from .remote import adopt, refresh
from .sender import claimed_ids, sender
from .validation import Problem, PublishRequest, find_problems, in_past


class ValidationFailed(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("The request has problems.")
        self.problems = problems


#: Two requests at the same time must not both pass the check for duplicates, and
#: two retries must not both send.
_one_at_a_time = threading.Lock()


def channels() -> list[RemoteChannel]:
    with connect() as client:
        return client.channels()


def publish(request: PublishRequest) -> list[Publication]:
    if request.mode == "now" and not request.confirmed:
        raise PublishError("not_confirmed", "Posting right away needs a confirmation.")
    by_id = {channel.id: channel for channel in channels()}

    with _one_at_a_time:
        problems = find_problems(request, list(by_id.values()))
        if problems:
            raise ValidationFailed(problems)

        batch_id = new_id()
        publications = []
        for item in request.items:
            clip = store.get_clip(item.clip_id)
            export = exports.current(item.clip_id)
            channel = by_id[item.integration_id]
            publications.append(
                Publication(
                    id=new_id(),
                    batch_id=batch_id,
                    clip_id=item.clip_id,
                    clip_title=clip.title if clip else "",
                    export_id=export.id if export else "",
                    integration_id=channel.id,
                    channel_name=channel.name,
                    provider=channel.identifier,
                    mode=request.mode,
                    content=item.content,
                    title=item.title.strip(),
                    settings=item.settings,
                    own_contribution=request.own_contribution.strip(),
                    scheduled_at=request.moment(),
                )
            )
        publish_store.create(publications)
        sender.submit([publication.id for publication in publications])
    return publications


def retry(publication_id: str, *, confirmed: bool = False) -> Publication:
    """Continue at the step that failed, without ever posting twice.

    ``confirmed`` accepts the two things only the user can decide: posting while a
    first attempt may have worked, and posting now when the planned time passed.
    """
    with _one_at_a_time:
        publication = _idle(publication_id)
        if publication.status != "failed":
            raise PublishError("not_failed", "Only a failed publication can be retried.")

        existing = None
        if _may_exist(publication):
            existing = _look_again(publication, confirmed=confirmed)
            publication = get(publication_id)
            if publication.status != "failed":
                return publication

        mode, scheduled_at = publication.mode, publication.scheduled_at
        if mode == "schedule" and scheduled_at is not None and in_past(scheduled_at):
            if not confirmed:
                raise PublishError("date_in_past", "The planned time has passed.")
            mode, scheduled_at = "now", None

        if existing is not None:
            with connect() as client:
                _delete_remote(client, publication, existing.id)
        publish_store.update(
            publication_id,
            status="uploaded" if publication.media_id else "pending",
            mode=mode,
            scheduled_at=scheduled_at,
            create_started_at=None,
            remote_post_id=None,
            remote_url=None,
            error_code=None,
            error=None,
            retry_at=None,
        )
        sender.submit([publication_id])
        return get(publication_id)


def _may_exist(publication: Publication) -> bool:
    return publication.remote_post_id is not None or publication.outcome_unknown


def _look_again(publication: Publication, *, confirmed: bool) -> RemotePost | None:
    """Look for the post in Postiz and take over its state.

    None means it can be created. A post in the state ERROR can be replaced.
    """
    try:
        with connect() as client:
            post = matching.look_up(client, publication, claimed_ids())
    except PublishError as exc:
        if confirmed and exc.code in ("unknown_outcome", "postiz_error"):
            return None
        raise
    if post is None:
        return None
    adopt(publication, post)
    if get(publication.id).error_code == "unknown_outcome" and not confirmed:
        raise PublishError("unknown_outcome", "The platform did not confirm the post.")
    return post


def remove(publication_id: str, *, confirmed: bool = False) -> None:
    """Remove a publication, and its post in Postiz when that is not online yet.

    ``confirmed`` removes it here even when Postiz cannot be asked.
    """
    with _one_at_a_time:
        publication = _idle(publication_id)
        if publication.status != "published" and _may_exist(publication):
            try:
                _remove_remote(publication)
            except PublishError:
                if not confirmed:
                    raise
        publish_store.delete(publication_id)


def _remove_remote(publication: Publication) -> None:
    with connect() as client:
        post_id = publication.remote_post_id
        if post_id is None:
            post = matching.look_up(client, publication, claimed_ids())
            if post is None:
                return
            post_id = post.id
        _delete_remote(client, publication, post_id)


def _delete_remote(client: PostizClient, publication: Publication, post_id: str) -> None:
    try:
        client.delete_post(post_id)
    except PublishError:
        # Postiz also answers with an error when the post is already gone.
        known = replace(publication, remote_post_id=post_id)
        if matching.look_up(client, known, ()) is not None:
            raise


def calendar(start: str | None, end: str | None, *, ask_postiz: bool) -> list[Publication]:
    if ask_postiz:
        with _one_at_a_time, connect() as client:
            refresh(client)
    return publish_store.list_between(start, end)


def get(publication_id: str) -> Publication:
    publication = publish_store.get(publication_id)
    if publication is None:
        raise PublishError("not_found", "There is no such publication.")
    return publication


def _idle(publication_id: str) -> Publication:
    publication = get(publication_id)
    if publication.sending or sender.is_active(publication_id):
        raise PublishError("busy", "This publication is being sent.")
    return publication
