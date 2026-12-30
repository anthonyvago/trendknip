"""Sends publications to Postiz, one after the other, in the background.

Each step is stored before the next one starts, so a retry continues where it
stopped:

1. ``pending``: the clip still has to be uploaded.
2. ``uploaded``: the file is in Postiz, the post is not.
3. ``draft`` or ``scheduled``: the post exists.

Step 2 to 3 is the dangerous one. ``create_started_at`` is stored before the call
and removed only when the post certainly was not created.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .. import db
from ..db import publish_store
from ..db.models import utcnow
from ..db.publish_store import Publication
from . import exports, matching
from .client import MARKER, Media, PostizClient
from .connection import connect
from .errors import PublishError
from .providers import post_settings
from .remote import adopt
from .validation import in_past

log = logging.getLogger(__name__)


class Sender:
    def __init__(self) -> None:
        #: Guards every "check, then act" on publications. Never held while waiting
        #: for Postiz, because one slow server would then stop everything.
        self.lock = threading.RLock()
        self._turn = threading.Lock()
        self._active: set[str] = set()
        self._progress: dict[str, float] = {}
        #: Per account: Postiz refuses new posts until this moment.
        self._blocked_until: dict[str, datetime] = {}

    def is_active(self, publication_id: str) -> bool:
        """Whether something is working on this publication right now."""
        return publication_id in self._active

    def is_working(self) -> bool:
        """Whether anything is being sent. What Postiz has planned does not need this app."""
        return bool(self._active)

    def progress(self, publication_id: str) -> float | None:
        return self._progress.get(publication_id)

    def claim(self, publication_ids: list[str]) -> None:
        """Reserve publications for one task, under :attr:`lock`."""
        self._active.update(publication_ids)

    def release(self, publication_id: str) -> None:
        with self.lock:
            self._active.discard(publication_id)

    def start(self, publication_ids: list[str]) -> None:
        """Send claimed publications in the background, and release them."""
        threading.Thread(
            target=self._run, args=(publication_ids,), name="publish", daemon=True
        ).start()

    def wait(self, timeout: float = 30.0) -> None:
        """Block until nothing is being sent. For tests."""
        deadline = time.monotonic() + timeout
        while self._active:
            if time.monotonic() > deadline:
                raise TimeoutError
            time.sleep(0.01)

    def _run(self, publication_ids: list[str]) -> None:
        try:
            with self._turn:
                for publication_id in publication_ids:
                    try:
                        self.send(publication_id)
                    except Exception as exc:
                        # The database refused even the failure. The rest must go on;
                        # this one shows up as interrupted when it is read again.
                        log.error("Could not store a failure: %s", type(exc).__name__)
                    finally:
                        self.release(publication_id)
        finally:
            db.reset_connections()

    def send(self, publication_id: str) -> None:
        """Take one publication through the steps that are left."""
        publication = publish_store.get(publication_id)
        if publication is None:
            return
        try:
            client = connect()
            media = self._upload(client, publication)
            self._create(client, publication, media)
        except PublishError as exc:
            self._fail(publication, exc)
        except Exception as exc:
            # Only the type: a message can contain the text of the post.
            log.error("Publishing failed: %s", type(exc).__name__)
            code = "unknown_outcome" if publication.create_started_at else "internal"
            self._fail(publication, PublishError(code, type(exc).__name__))
        finally:
            self._progress.pop(publication_id, None)

    def _upload(self, client: PostizClient, publication: Publication) -> Media:
        if publication.media_id is not None and publication.media_path is not None:
            return Media(id=publication.media_id, path=publication.media_path)

        shared = publish_store.shared_media(publication.batch_id, publication.clip_id)
        if shared is not None:
            media = Media(id=shared[0], path=shared[1])
        else:
            export = exports.ensure(publication.clip_id, publication.export_id)
            publish_store.update(publication.id, export_id=export.id)
            media = client.upload(Path(export.path), self._report(publication.id))
        publication.media_id, publication.media_path = media.id, media.path
        publish_store.update(
            publication.id, media_id=media.id, media_path=media.path, status="uploaded"
        )
        return media

    def _report(self, publication_id: str) -> Callable[[float], None]:
        def report(fraction: float) -> None:
            self._progress[publication_id] = fraction

        return report

    def _create(self, client: PostizClient, publication: Publication, media: Media) -> None:
        # Postiz publishes a post with a date in the past right away.
        if publication.mode == "schedule" and in_past(publication.scheduled_at or utcnow()):
            raise PublishError("date_in_past", "The planned time passed before this was sent.")
        self._respect_limit(client.account)

        settings = post_settings(publication.provider, publication.title, publication.settings)
        publish_store.mark_create_started(publication.id)
        publication.create_started_at = utcnow()
        try:
            post_id, wait = client.create_post(
                mode=publication.mode,
                date=datetime.fromisoformat(publication.scheduled_at or utcnow()),
                integration_id=publication.integration_id,
                content=publication.content,
                media=media,
                settings=settings | {MARKER: publication.id},
            )
        except PublishError as exc:
            if exc.uncertain:
                self._settle(client, publication)
                return
            publish_store.update(publication.id, create_started_at=None)
            if exc.retry_after_s is not None:
                exc.retry_at = self._block(client.account, exc.retry_after_s)
            raise

        publish_store.update(
            publication.id,
            status="draft" if publication.mode == "draft" else "scheduled",
            remote_post_id=post_id,
        )
        if wait is not None:
            self._block(client.account, wait)

    def _settle(self, client: PostizClient, publication: Publication) -> None:
        """The call to create the post broke off: look whether it worked anyway."""
        try:
            post = matching.look_up(client, publication, claimed_ids())
        except PublishError:
            post = None
        if post is None:
            raise PublishError(
                "unknown_outcome", "The connection broke while creating the post.", uncertain=True
            )
        adopt(publication, post)

    def _respect_limit(self, account: str) -> None:
        until = self._blocked_until.get(account)
        if until is not None and until > datetime.now(UTC):
            raise PublishError("rate_limited", "The hourly limit is reached.", retry_at=until)

    def _block(self, account: str, seconds: int) -> datetime:
        self._blocked_until[account] = until = datetime.now(UTC) + timedelta(seconds=seconds)
        return until

    @staticmethod
    def _fail(publication: Publication, error: PublishError) -> None:
        publish_store.update(
            publication.id,
            status="failed",
            error_code=error.code,
            error=error.quote,
            retry_at=error.retry_at and error.retry_at.isoformat(timespec="seconds"),
            failed_at=utcnow(),
        )


def claimed_ids() -> set[str]:
    """Posts in Postiz that already belong to a publication."""
    return {p.remote_post_id for p in publish_store.list_all() if p.remote_post_id is not None}


sender = Sender()
