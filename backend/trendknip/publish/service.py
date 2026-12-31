"""What the interface can ask for: publish, retry, remove, and refresh."""

from __future__ import annotations

from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from ..db import publish_store, store
from ..db.models import new_id
from ..db.publish_store import Publication
from ..jobs import exports as export_jobs
from . import exports, matching
from .client import PostizClient, RemoteChannel, RemotePost
from .connection import connect
from .errors import PublishError
from .providers import PROVIDERS
from .refresh import refresh
from .remote import adopt
from .sender import claimed_ids, sender
from .validation import (
    Problem,
    PublishItem,
    PublishRequest,
    content_problems,
    find_problems,
    in_past,
)

#: Too close to its moment, Postiz can publish a post while it is being replaced.
IMMINENT = timedelta(minutes=2)

#: "Post now" means now. Later than this, the user has to say so again.
NOW_IS_OVER = timedelta(minutes=10)


class ValidationFailed(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("The request has problems.")
        self.problems = problems


def channels() -> list[RemoteChannel]:
    return connect().channels()


def publish(request: PublishRequest) -> list[Publication]:
    if request.mode == "now" and not request.confirmed:
        raise PublishError("not_confirmed", "Posting right away needs a confirmation.")
    if request.replaces is not None:
        return [_replace(request, request.replaces)]
    by_id = {channel.id: channel for channel in channels()}

    with sender.lock:
        problems = find_problems(request, list(by_id.values()))
        if problems:
            raise ValidationFailed(problems)

        batch_id = new_id()
        publications = [
            _publication(request, item, by_id[item.integration_id], batch_id)
            for item in request.items
        ]
        publish_store.create(publications)
        ids = [publication.id for publication in publications]
        sender.claim(ids)
        sender.start(ids)
    return publications


def _publication(
    request: PublishRequest, item: PublishItem, channel: RemoteChannel, batch_id: str
) -> Publication:
    clip = store.get_clip(item.clip_id)
    export = exports.current(clip) if clip else None
    return Publication(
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
        settings={name: item.settings[name] for name in PROVIDERS[channel.identifier].required},
        own_contribution=request.own_contribution.strip(),
        scheduled_at=request.moment(item),
    )


def _replace(request: PublishRequest, publication_id: str) -> Publication:
    """Send a changed version, once the earlier post is certainly gone.

    The API of Postiz has no documented way to change a post. The new version is a new
    publication, so a lost request of the earlier one is never taken for it.
    """
    with _claimed(publication_id):
        old = get(publication_id)
        item = request.items[0]
        same = (item.clip_id, item.integration_id) == (old.clip_id, old.integration_id)
        if len(request.items) > 1 or not same:
            raise PublishError("invalid_request", "A post keeps its clip and its channel.")

        client = connect()
        channels = client.channels()
        problems = find_problems(request, channels)
        if problems:
            raise ValidationFailed(problems)
        channel = next(c for c in channels if c.id == item.integration_id)
        new = _publication(request, item, channel, new_id())
        if new.export_id and new.export_id == old.export_id:
            new.media_id, new.media_path = old.media_id, old.media_path

        _make_room(client, old, request.accept)
        with sender.lock:
            publish_store.replace(old.id, new)
            sender.claim([new.id])
            sender.start([new.id])
        return new


def _make_room(client: PostizClient, old: Publication, accept: Collection[str]) -> None:
    """Delete the post of a publication in Postiz, unless it is or may go online."""
    post = _look_again(client, old, accept) if _may_exist(old) else None
    _refuse_published(old.id)
    if post is None:
        return
    if post.state == "QUEUE" and post.publishDate <= datetime.now(UTC) + IMMINENT:
        raise PublishError("being_published", "Postiz is publishing this post.")
    _delete_remote(client, old, post)


def retry(publication_id: str, accept: Collection[str] = ()) -> Publication:
    """Continue at the step that failed, without ever posting twice.

    Some risks only the user can take. Each has a code, and is raised as an error
    until that code is in ``accept``.
    """
    with _claimed(publication_id) as claim:
        publication = get(publication_id)
        if publication.status != "failed":
            raise PublishError("not_failed", "Only a failed publication can be retried.")
        _refuse_duplicate(publication)

        client = connect()
        refused_post = None
        if _may_exist(publication):
            refused_post = _look_again(client, publication, accept)
            publication = get(publication_id)
            if publication.status != "failed":
                return publication

        _check_again(client, publication)
        mode, scheduled_at = publication.mode, publication.scheduled_at
        if mode == "schedule" and scheduled_at is not None and in_past(scheduled_at):
            _require("date_in_past", accept, "The planned time has passed.")
            mode, scheduled_at = "now", None
        elif mode == "now" and _is_long_ago(publication.failed_at):
            _require("not_confirmed", accept, "This was meant to be posted a while ago.")

        if refused_post is not None:
            _delete_remote(client, publication, refused_post)
        with sender.lock:
            # Asking Postiz took a while, and the clip can be published again since.
            _refuse_duplicate(publication)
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
                failed_at=None,
            )
            claim.hand_over()
            sender.start([publication_id])
        return get(publication_id)


def _refuse_duplicate(publication: Publication) -> None:
    with sender.lock:
        for other in publish_store.list_for_clip(publication.clip_id, publication.integration_id):
            open_or_done = (
                other.status != "failed"
                or other.error_code == "unknown_outcome"
                or sender.is_active(other.id)
            )
            if other.id != publication.id and open_or_done:
                raise PublishError(
                    "duplicate",
                    "Another publication of this clip goes to the same channel.",
                    publication_id=other.id,
                )


def _may_exist(publication: Publication) -> bool:
    return publication.remote_post_id is not None or publication.outcome_unknown


def _look_again(
    client: PostizClient, publication: Publication, accept: Collection[str]
) -> RemotePost | None:
    """Look for the post in Postiz and take over its state.

    None means it can be created. A post in the state ERROR can be replaced.
    """
    try:
        post = matching.look_up(client, publication, claimed_ids())
    except PublishError as exc:
        if exc.code == "unknown_outcome" and exc.code in accept:
            return None
        raise
    if post is None:
        if publication.remote_post_id is not None:
            _require("remote_missing", accept, "The post is no longer in Postiz.")
        return None
    adopt(publication, post)
    if get(publication.id).error_code == "unknown_outcome":
        _require("unknown_outcome", accept, "The platform did not confirm the post.")
    return post


def _check_again(client: PostizClient, publication: Publication) -> None:
    """The clip, the rights, and the channel can have changed since publishing."""
    request = PublishRequest.model_construct(
        mode=publication.mode,
        own_contribution=publication.own_contribution,
        items=[
            PublishItem.model_construct(
                clip_id=publication.clip_id,
                integration_id=publication.integration_id,
                content=publication.content,
                title=publication.title,
                settings=publication.settings,
            )
        ],
    )
    problems = content_problems(request, client.channels())
    if _export_changed(publication):
        problems.append(Problem(index=0, field="clip_id", code="export_changed"))
    if problems:
        raise ValidationFailed(problems)


def _export_changed(publication: Publication) -> bool:
    """Whether the video the user chose is gone, or no longer shows the clip."""
    if not publication.export_id:
        return False
    export = store.get_export(publication.export_id)
    clip = store.get_clip(publication.clip_id)
    if publication.media_id is None and (export is None or not exports.is_intact(export)):
        return True
    return export is not None and clip is not None and not exports.is_current(export, clip)


def _is_long_ago(moment: str | None) -> bool:
    return moment is None or datetime.fromisoformat(moment) < datetime.now(UTC) - NOW_IS_OVER


def _require(code: str, accept: Collection[str], message: str) -> None:
    if code not in accept:
        raise PublishError(code, message)


def remove(publication_id: str, *, local_only: bool = False) -> None:
    """Remove a publication and its post in Postiz, unless that post is online.

    ``local_only`` never contacts Postiz.
    """
    with _claimed(publication_id):
        publication = get(publication_id)
        if not local_only:
            if publication.status != "published" and _may_exist(publication):
                _remove_remote(publication)
            _refuse_published(publication_id)
        publish_store.delete(publication_id)


def _remove_remote(publication: Publication) -> None:
    client = connect()
    post = matching.look_up(client, publication, claimed_ids())
    if post is None:
        return
    # What we knew can be old: the post may be online by now.
    adopt(publication, post)
    _refuse_published(publication.id)
    _delete_remote(client, publication, post)


def _refuse_published(publication_id: str) -> None:
    if get(publication_id).status == "published":
        raise PublishError(
            "already_published", "This post is already online.", publication_id=publication_id
        )


def _delete_remote(client: PostizClient, publication: Publication, post: RemotePost) -> None:
    try:
        client.delete_post(post.id)
    except PublishError:
        # Postiz also answers with an error when the post is already gone.
        if any(p.id == post.id for p in matching.fetch_posts(client, [publication])):
            raise


def ask_postiz() -> None:
    refresh(connect())


def calendar(start: str | None, end: str | None) -> list[Publication]:
    for publication in publish_store.list_between(start, end):
        _recover(publication)
    return publish_store.list_between(start, end)


def changed_since(publications: list[Publication]) -> set[str]:
    """Which clips look or sound different now than in the post that is planned or online."""
    look = export_jobs.Look.now()
    changed = set()
    for publication in publications:
        if publication.status not in ("scheduled", "published"):
            continue
        export = store.get_export(publication.export_id)
        clip = store.get_clip(publication.clip_id)
        # Exports of the first version do not say what they looked like.
        if export and clip and export.fingerprint and not exports.is_current(export, clip, look):
            changed.add(publication.id)
    return changed


def get(publication_id: str) -> Publication:
    publication = publish_store.get(publication_id)
    if publication is None:
        raise PublishError("not_found", "There is no such publication.")
    if _recover(publication):
        return get(publication_id)
    return publication


def _recover(publication: Publication) -> bool:
    """Free a publication that nothing works on although it says so."""
    if not publication.sending:
        return False
    with sender.lock:
        if sender.is_active(publication.id):
            return False
        # Finished in the meantime: then this changes nothing.
        publish_store.fail_interrupted(publication.id)
    return True


class _Claim:
    def __init__(self) -> None:
        self.handed_over = False

    def hand_over(self) -> None:
        """Leave the release to the sender."""
        self.handed_over = True


@contextmanager
def _claimed(publication_id: str) -> Iterator[_Claim]:
    """Keep every other action away from a publication, without waiting for one."""
    with sender.lock:
        if sender.is_active(publication_id):
            raise PublishError("busy", "This publication is being sent or removed.")
        get(publication_id)
        sender.claim([publication_id])
    claim = _Claim()
    try:
        yield claim
    finally:
        if not claim.handed_over:
            sender.release(publication_id)
