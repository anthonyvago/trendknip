"""Sending to Postiz: every failure point, and never a post twice."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fake_postiz import CHANNELS, KEY, FakePostiz, Phase
from publish_fixtures import (
    INSTAGRAM,
    LINKEDIN,
    TIKTOK,
    YOUTUBE,
    add_export,
    later,
    make_clip,
    one_per_channel,
    request,
)

from trendknip import config, db, paths
from trendknip.db import publish_store, rights_store, store
from trendknip.db.models import Clip
from trendknip.db.publish_store import Publication
from trendknip.publish import matching, refresh, service
from trendknip.publish.errors import PublishError
from trendknip.publish.sender import Sender, sender
from trendknip.publish.validation import PublishRequest

pytestmark = pytest.mark.usefixtures("initialised_db", "fake_postiz")


def send(clip: Clip, *channels: dict[str, Any], **options: Any) -> list[Publication]:
    created = service.publish(PublishRequest(**request(clip, *channels, **options)))
    assert all(p.status == "pending" for p in created)
    sender.wait()
    return [service.get(p.id) for p in created]


def retry(publication: Publication, *accept: str) -> Publication:
    service.retry(publication.id, accept)
    sender.wait()
    return service.get(publication.id)


def refused(call: Any, *args: Any, **options: Any) -> str:
    with pytest.raises(PublishError) as error:
        call(*args, **options)
    return error.value.code


@pytest.fixture
def settled(monkeypatch: pytest.MonkeyPatch) -> None:
    """As if enough time passed since the connection broke."""
    monkeypatch.setattr(matching, "SETTLE_S", 0)


class TestSending:
    def test_one_upload_serves_all_channels(self, fake_postiz: FakePostiz) -> None:
        sent = send(make_clip(), YOUTUBE, INSTAGRAM, TIKTOK, LINKEDIN)

        assert [p.status for p in sent] == ["draft"] * 4
        assert fake_postiz.count("POST /upload") == 1
        assert len(fake_postiz.posts) == 4
        assert {p.remote_post_id for p in sent} == {post["id"] for post in fake_postiz.posts}

    @pytest.mark.parametrize(
        ("mode", "status", "state"),
        [("draft", "draft", "DRAFT"), ("schedule", "scheduled", "QUEUE")]
        + [("now", "scheduled", "QUEUE")],
    )
    def test_modes(self, fake_postiz: FakePostiz, mode: str, status: str, state: str) -> None:
        [sent] = send(make_clip(), YOUTUBE, mode=mode)

        assert (sent.status, fake_postiz.posts[0]["state"]) == (status, state)

    def test_clips_spread_over_days(self, fake_postiz: FakePostiz) -> None:
        days = [later(days=2), later(days=3)]
        items = [
            {"clip_id": make_clip().id, **LINKEDIN, "content": "x", "scheduled_at": day}
            for day in days
        ]
        service.publish(PublishRequest(mode="schedule", items=items))
        sender.wait()

        assert [p.scheduled_at for p in publish_store.list_all()] == days
        dates = [post["publishDate"][:16] for post in fake_postiz.posts]
        assert dates == [day[:16] for day in days]

    def test_the_post_as_postiz_gets_it(self, fake_postiz: FakePostiz) -> None:
        text = "Tom & Jerry <3\n\nRegel twee #tag"
        send(make_clip(), {**TIKTOK, "content": text}, mode="schedule", scheduled_at=later(days=2))

        [post] = fake_postiz.posts
        settings = json.loads(post["settings"])
        assert fake_postiz.text_of(post) == text
        assert settings["__type"] == "tiktok"
        assert settings["duet"] is False
        assert settings["autoAddMusic"] == "no"
        assert post["publishDate"].endswith(".000Z")

    def test_only_known_settings_are_passed_on(self, fake_postiz: FakePostiz) -> None:
        channel = {**YOUTUBE, "settings": {"type": "public", "__type": "x", "thumbnail": "evil"}}
        send(make_clip(), channel)

        settings = json.loads(fake_postiz.posts[0]["settings"])
        assert set(settings) == {"__type", "type", "title", "trendknip_id"}
        assert settings["__type"] == "youtube"

    def test_one_failing_channel_leaves_the_others_alone(self, fake_postiz: FakePostiz) -> None:
        body = {"message": "Account suspended"}
        fake_postiz.answer("POST /posts", 400, body, phase="received")

        bad, good, also_good = send(make_clip(), YOUTUBE, INSTAGRAM, LINKEDIN)

        assert (bad.status, bad.error_code) == ("failed", "postiz_refused")
        assert bad.error == "Account suspended"
        assert (good.status, also_good.status) == ("draft", "draft")
        assert retry(bad).status == "draft"
        assert fake_postiz.count("POST /upload") == 1
        assert one_per_channel(fake_postiz)

    def test_clips_without_export_are_rendered_first(self, fake_postiz: FakePostiz) -> None:
        clips = [make_clip(exported=False), make_clip(exported=False)]
        payload = request(clips[0], YOUTUBE, INSTAGRAM)
        payload["items"] += request(clips[1], YOUTUBE)["items"]

        created = service.publish(PublishRequest(**payload))
        sender.wait()

        sent = [service.get(p.id) for p in created]
        assert [p.status for p in sent] == ["draft"] * 3
        # One upload per clip, never the video of the other clip.
        assert sent[0].media_id == sent[1].media_id != sent[2].media_id
        assert sent[2].export_id == store.list_exports(clips[1].id)[0].id

    def test_a_plan_that_passed_during_the_upload_is_not_posted(
        self, fake_postiz: FakePostiz
    ) -> None:
        clip = make_clip()
        fake_postiz.cut("POST /upload", "received")
        [failed] = send(clip, mode="schedule")
        publish_store.update(failed.id, scheduled_at=later(minutes=-1))

        assert refused(service.retry, failed.id) == "date_in_past"
        assert fake_postiz.posts == []

        # Accepted: it goes out now.
        sent = retry(failed, "date_in_past")
        assert (sent.mode, sent.scheduled_at, sent.status) == ("now", None, "scheduled")

    def test_records_survive_the_clean_up_of_the_clip(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        [sent] = send(clip)
        with db.connection() as conn:
            conn.execute("DELETE FROM sources")

        assert store.get_clip(clip.id) is None
        kept = service.get(sent.id)
        assert (kept.clip_title, kept.status) == ("Een clip", "draft")


CALLS_AND_PHASES = [
    (call, phase) for call in ("POST /upload", "POST /posts") for phase in ("received", "handled")
]


@pytest.mark.usefixtures("settled")
class TestNeverTwice:
    @pytest.mark.parametrize("old_version", [False, True])
    @pytest.mark.parametrize("mode", ["draft", "schedule", "now"])
    @pytest.mark.parametrize(("call", "phase"), CALLS_AND_PHASES)
    def test_a_broken_connection(
        self, fake_postiz: FakePostiz, call: str, phase: Phase, mode: str, old_version: bool
    ) -> None:
        fake_postiz.old_version = old_version
        fake_postiz.cut(call, phase)

        sent = send(make_clip(), YOUTUBE, INSTAGRAM, mode=mode)

        for _ in range(3):
            sent = [retry(p) if p.status == "failed" else p for p in sent]

        assert [p.status for p in sent] == [_final(mode)] * 2
        assert len(fake_postiz.posts) == 2
        assert one_per_channel(fake_postiz)

    def test_the_lost_answer_is_found_right_away(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")

        [sent] = send(make_clip())

        assert sent.status == "draft"
        assert sent.remote_post_id == fake_postiz.posts[0]["id"]

    def test_postiz_unreachable_after_the_lost_answer(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        for _ in range(3):
            fake_postiz.cut("GET /posts", "received")

        [sent] = send(make_clip())
        assert (sent.status, sent.error_code) == ("failed", "unknown_outcome")

        # Still no answer: not sent, not even when the user insists.
        assert refused(service.retry, sent.id) == "unreachable"
        assert refused(service.retry, sent.id, ["unknown_outcome"]) == "unreachable"

        assert retry(sent).status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_a_server_error_after_creating(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.answer("POST /posts", 504, {}, phase="handled")

        [sent] = send(make_clip())

        assert sent.status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_an_answer_without_an_id(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.answer("POST /posts", 200, {}, phase="handled")

        [sent] = send(make_clip())

        assert sent.status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_a_post_moved_and_edited_in_postiz_is_still_found(
        self, fake_postiz: FakePostiz
    ) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip(), mode="schedule")
        [post] = fake_postiz.posts
        # An edit in Postiz rewrites the settings and drops our marker.
        post |= {"publishDate": later(days=90), "content": "<p>x</p>", "settings": "{}"}

        found = retry(sent)

        assert found.status == "scheduled"
        assert found.scheduled_at == post["publishDate"]
        assert len(fake_postiz.posts) == 1

    def test_the_same_text_from_elsewhere_is_not_mistaken_for_ours(
        self, fake_postiz: FakePostiz
    ) -> None:
        clip = make_clip()
        send(clip)
        fake_postiz.posts[0] |= {"id": "by-hand", "settings": "{}", "attachments": []}
        publish_store.delete(publish_store.list_all()[0].id)
        fake_postiz.cut("POST /posts", "received")

        [sent] = send(clip)
        assert sent.error_code == "unknown_outcome"

        assert retry(sent).status == "draft"
        assert len(fake_postiz.posts) == 2

    def test_a_post_deleted_in_postiz_can_be_made_again(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts.clear()
        service.ask_postiz()
        gone = service.get(sent.id)
        assert (gone.status, gone.error_code) == ("failed", "remote_missing")

        assert refused(service.retry, gone.id) == "remote_missing"
        assert retry(gone, "remote_missing").status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_another_account_does_not_make_posts_look_absent(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())
        [scheduled] = send(make_clip(), mode="schedule")
        channels, fake_postiz.channels = fake_postiz.channels, []

        assert refused(service.retry, sent.id) == "unknown_outcome"
        assert refused(service.remove, scheduled.id) == "unknown_outcome"
        service.ask_postiz()
        assert service.get(scheduled.id).status == "scheduled"

        fake_postiz.channels = channels
        assert retry(sent).status == "draft"
        assert len(fake_postiz.posts) == 2


def _final(mode: str) -> str:
    return "draft" if mode == "draft" else "scheduled"


def test_a_request_that_may_still_be_running_is_not_repeated(fake_postiz: FakePostiz) -> None:
    fake_postiz.cut("POST /posts", "received")
    [sent] = send(make_clip())

    # Not in the list, but that can change any second.
    assert sent.error_code == "unknown_outcome"
    assert refused(service.retry, sent.id) == "unknown_outcome"

    assert retry(sent, "unknown_outcome").status == "draft"
    assert len(fake_postiz.posts) == 1


@pytest.mark.usefixtures("settled")
class TestCrash:
    """The app is killed for real, at every point where Postiz is involved."""

    @pytest.mark.parametrize("mode", ["draft", "schedule", "now"])
    @pytest.mark.parametrize(("call", "phase"), CALLS_AND_PHASES)
    def test_killed_while_sending(
        self, fake_postiz: FakePostiz, call: str, phase: Phase, mode: str
    ) -> None:
        clip = make_clip()
        app: list[subprocess.Popen[bytes]] = []

        def kill() -> None:
            app[0].kill()
            app[0].wait()

        fake_postiz.do(call, phase, kill)
        payload = json.dumps(request(clip, YOUTUBE, INSTAGRAM, mode=mode))
        app.append(
            subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("publish_process.py")), payload],
                env=os.environ
                | {
                    "TRENDKNIP_SECRET_POSTIZ_API_KEY": f"{fake_postiz.address} {KEY}",
                    paths.ENV_HOME: os.environ[paths.ENV_HOME],
                },
                stdin=subprocess.PIPE,
            )
        )
        app[0].stdin.write(b"go")  # type: ignore[union-attr]
        app[0].stdin.close()  # type: ignore[union-attr]
        assert app[0].wait(30) != 0

        # The next start: nothing goes out by itself.
        before = len(fake_postiz.posts)
        publish_store.fail_interrupted()
        stopped = publish_store.list_all()
        assert [p.status for p in stopped] == ["failed"] * 2
        assert len(fake_postiz.posts) == before
        first = next(p for p in stopped if p.integration_id == "ch-youtube")
        unknown = call == "POST /posts"
        assert first.error_code == ("unknown_outcome" if unknown else "interrupted")

        assert [retry(p).status for p in stopped] == [_final(mode)] * 2
        assert len(fake_postiz.posts) == 2
        assert one_per_channel(fake_postiz)

    def test_stopped_between_the_answer_and_storing_it(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real = publish_store.update

        def update(publication_id: str, **values: Any) -> None:
            if "remote_post_id" in values:
                raise OSError("disk full")
            real(publication_id, **values)

        monkeypatch.setattr(publish_store, "update", update)
        [sent] = send(make_clip())
        assert sent.error_code == "unknown_outcome"
        monkeypatch.setattr(publish_store, "update", real)

        assert retry(sent).status == "draft"
        assert len(fake_postiz.posts) == 1


class TestRetry:
    def test_a_post_the_platform_refused_is_replaced(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts[0] |= {"state": "ERROR", "error": "Video too short"}
        service.ask_postiz()
        failed = service.get(sent.id)
        assert (failed.error_code, failed.error) == ("platform_failed", "Video too short")

        assert retry(failed).status == "draft"
        assert [post["state"] for post in fake_postiz.posts] == ["DRAFT"]

    @pytest.mark.parametrize(
        "error",
        [
            None,
            "",
            "Your post was sent to Tiktok, but we couldn't confirm it was published.",
            "We couldn't post to Tiktok because your x channel needs to be reconnected.",
        ],
    )
    def test_a_post_that_may_be_online_needs_a_confirmation(
        self, fake_postiz: FakePostiz, error: str | None
    ) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts[0] |= {"state": "ERROR", "error": error}
        service.ask_postiz()
        assert service.get(sent.id).error_code == "unknown_outcome"

        assert refused(service.retry, sent.id) == "unknown_outcome"
        assert len(fake_postiz.posts) == 1
        assert retry(sent, "unknown_outcome").status == "draft"

    def test_only_after_a_failure(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())

        assert refused(service.retry, sent.id) == "not_failed"
        assert refused(service.retry, "nothing") == "not_found"

    def test_not_while_sending(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        sender.claim([sent.id])

        assert refused(service.retry, sent.id) == "busy"
        assert refused(service.remove, sent.id) == "busy"
        assert refused(service.remove, sent.id, local_only=True) == "busy"
        sender.release(sent.id)

    def test_a_stranded_publication_can_be_retried(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts.clear()
        publish_store.update(sent.id, status="pending", remote_post_id=None, create_started_at=None)

        assert service.get(sent.id).error_code == "interrupted"
        assert retry(sent).status == "draft"

    def test_not_when_the_clip_was_published_again(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
        [failed] = send(clip, mode="now")
        [again] = send(clip, mode="now")

        with pytest.raises(PublishError) as error:
            service.retry(failed.id, ["unknown_outcome", "remote_missing", "not_confirmed"])

        assert (error.value.code, error.value.publication_id) == ("duplicate", again.id)
        assert len(fake_postiz.posts) == 1

    def test_published_again_while_the_retry_asks_postiz(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
        [failed] = send(clip, mode="now")
        real = service.content_problems
        others: list[Publication] = []

        def slow(*args: Any) -> Any:
            if not others:
                others.extend(service.publish(PublishRequest(**request(clip, mode="now"))))
            return real(*args)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(service, "content_problems", slow)
            assert refused(service.retry, failed.id) == "duplicate"
        sender.wait()
        assert len(fake_postiz.posts) == 1

    def test_many_retries_at_once_send_once(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
        [failed] = send(make_clip())

        def attempt(_: int) -> str:
            try:
                service.retry(failed.id)
            except PublishError as exc:
                return exc.code
            return "sent"

        with ThreadPoolExecutor(8) as pool:
            answers = Counter(pool.map(attempt, range(8)))
        sender.wait()

        assert answers["sent"] == 1
        assert set(answers) <= {"sent", "busy", "not_failed"}
        assert len(fake_postiz.posts) == 1

    def test_each_risk_is_asked_separately(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "received")
        [sent] = send(make_clip(), mode="schedule")
        publish_store.update(sent.id, scheduled_at=later(hours=-20))

        assert refused(service.retry, sent.id) == "unknown_outcome"
        assert refused(service.retry, sent.id, ["unknown_outcome"]) == "date_in_past"
        assert refused(service.retry, sent.id, ["date_in_past"]) == "unknown_outcome"
        assert fake_postiz.posts == []

        assert retry(sent, "unknown_outcome", "date_in_past").mode == "now"

    def test_now_from_days_ago_needs_a_new_confirmation(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /upload", "received")
        [sent] = send(make_clip(), mode="now")
        publish_store.update(sent.id, failed_at=later(minutes=-11))

        assert refused(service.retry, sent.id) == "not_confirmed"
        assert retry(sent, "not_confirmed").status == "scheduled"

    def test_an_interrupted_now_counts_from_its_start(self) -> None:
        [sent] = send(make_clip(), mode="now")
        publish_store.update(
            sent.id,
            status="pending",
            created_at=later(days=-5),
            remote_post_id=None,
            create_started_at=None,
        )

        assert refused(service.retry, sent.id) == "not_confirmed"

    @pytest.fixture
    def not_uploaded(self, fake_postiz: FakePostiz) -> tuple[Clip, Publication]:
        clip = make_clip()
        fake_postiz.answer("POST /upload", 500, {}, phase="received")
        [failed] = send(clip)
        return clip, failed

    def test_checks_the_clip_and_the_rights_again(
        self, not_uploaded: tuple[Clip, Publication], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clip, failed = not_uploaded
        store.update_clip(clip.id, status="discarded")
        monkeypatch.setattr(rights_store, "get", lambda _: None)

        assert retry_problems(failed) == ["clip_not_approved", "rights_required"]

    def test_checks_the_channel_again(
        self, fake_postiz: FakePostiz, not_uploaded: tuple[Clip, Publication]
    ) -> None:
        fake_postiz.channels[3]["disabled"] = True

        assert retry_problems(not_uploaded[1]) == ["channel_disabled"]

    @pytest.mark.parametrize("change", ["gone", "replaced", "trimmed"])
    def test_does_not_send_another_video_than_was_chosen(
        self, fake_postiz: FakePostiz, not_uploaded: tuple[Clip, Publication], change: str
    ) -> None:
        clip, failed = not_uploaded
        file = Path(store.list_exports(clip.id)[0].path)
        if change == "gone":
            file.unlink()
        elif change == "replaced":
            file.write_bytes(b"something else")
        else:
            store.update_clip(clip.id, start_s=5)
        add_export(clip.id)

        assert retry_problems(failed) == ["export_changed"]
        assert fake_postiz.posts == []

    def test_an_uploaded_video_no_longer_needs_the_file(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
        [failed] = send(clip)
        Path(store.list_exports(clip.id)[0].path).unlink()

        assert retry(failed).status == "draft"


def retry_problems(publication: Publication) -> list[str]:
    with pytest.raises(service.ValidationFailed) as error:
        service.retry(publication.id)
    assert {p.index for p in error.value.problems} == {0}
    return [p.code for p in error.value.problems]


class TestLimit:
    def test_stops_when_postiz_says_the_hour_is_full(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.limit = 1

        first, second = send(make_clip(), YOUTUBE, INSTAGRAM)

        assert first.status == "draft"
        assert (second.status, second.error_code) == ("failed", "rate_limited")
        assert second.retry_at is not None
        assert later(minutes=45) < second.retry_at < later(minutes=55)
        assert fake_postiz.count("POST /posts") == 1

    def test_a_refusal_is_not_a_doubtful_outcome(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.limit = 0

        [sent] = send(make_clip())

        assert sent.error_code == "rate_limited"
        assert not sent.outcome_unknown
        assert fake_postiz.count("POST /upload") == 1
        fake_postiz.limit = None
        assert retry(sent).error_code == "rate_limited"
        assert fake_postiz.count("POST /posts") == 1


@pytest.fixture(autouse=True)
def _fresh_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sender, "_blocked_until", {})


class TestRemove:
    def test_takes_a_planned_post_out_of_postiz(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="schedule")

        service.remove(sent.id)

        assert fake_postiz.posts == []
        assert publish_store.list_all() == []

    def test_a_published_post_stays_online(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="now")
        fake_postiz.posts[0]["state"] = "PUBLISHED"

        # We do not know yet that it is online.
        assert service.get(sent.id).status == "scheduled"
        assert refused(service.remove, sent.id) == "already_published"
        assert service.get(sent.id).status == "published"
        assert refused(service.remove, sent.id) == "already_published"
        assert fake_postiz.count("DELETE /posts") == 0

        service.remove(sent.id, local_only=True)
        assert len(fake_postiz.posts) == 1
        assert publish_store.list_all() == []

    def test_already_gone_in_postiz(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts.clear()

        service.remove(sent.id)

        assert publish_store.list_all() == []

    @pytest.mark.parametrize("status", [404, 500])
    def test_gone_at_the_last_moment(self, fake_postiz: FakePostiz, status: int) -> None:
        [sent] = send(make_clip())
        fake_postiz.answer("DELETE /posts", status, {"message": "Post not found"}, phase="handled")

        service.remove(sent.id)

        assert publish_store.list_all() == []

    def test_a_failed_removal_keeps_the_record(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.answer("DELETE /posts", 500, {}, phase="received")
        assert refused(service.remove, sent.id) == "postiz_error"
        assert service.get(sent.id).status == "draft"

    def test_only_here_never_contacts_postiz(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip(), mode="schedule")
        assert sent.error_code == "unknown_outcome"
        before = len(fake_postiz.calls)

        service.remove(sent.id, local_only=True)

        assert len(fake_postiz.calls) == before
        assert len(fake_postiz.posts) == 1
        assert publish_store.list_all() == []

    def test_an_unknown_outcome_is_looked_up_first(
        self, fake_postiz: FakePostiz, settled: None
    ) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())

        service.remove(sent.id)

        assert fake_postiz.posts == []


def replace(old: Publication, *accept: str, **changes: Any) -> Publication:
    """Send a changed version of a publication, on LinkedIn."""
    mode = changes.pop("mode", "draft")
    payload = {
        "mode": mode,
        "confirmed": mode == "now",
        "replaces": old.id,
        "accept": accept,
        "items": [{"clip_id": old.clip_id, **LINKEDIN, "content": "Beter"}],
        **changes,
    }
    [new] = service.publish(PublishRequest(**payload))
    sender.wait()
    return service.get(new.id)


class TestReplace:
    def test_a_refused_post_with_another_text(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.answer("POST /posts", 400, {"message": "Too rude"}, phase="received")
        clip = make_clip()
        [old] = send(clip, LINKEDIN)

        new = replace(old)

        assert (new.status, new.content) == ("draft", "Beter")
        assert [fake_postiz.text_of(post) for post in fake_postiz.posts] == ["Beter"]
        assert [p.id for p in publish_store.list_all()] == [new.id]
        assert fake_postiz.count("POST /upload") == 1

    def test_a_planned_post_moves(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN, mode="schedule", scheduled_at=later(days=2))

        new = replace(old, mode="schedule", scheduled_at=later(days=3))

        [post] = fake_postiz.posts
        assert post["id"] == new.remote_post_id != old.remote_post_id
        assert new.scheduled_at is not None and old.scheduled_at is not None
        assert new.scheduled_at > old.scheduled_at

    def test_the_text_can_stay_the_same(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), {**LINKEDIN, "content": "Beter"})

        assert replace(old).status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_problems_come_before_anything_is_deleted(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN)

        with pytest.raises(service.ValidationFailed) as failed:
            replace(old, items=[{"clip_id": old.clip_id, **LINKEDIN, "content": "a" * 3001}])

        assert [p.code for p in failed.value.problems] == ["text_too_long"]
        assert service.get(old.id).status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_nothing_new_when_the_old_one_cannot_be_deleted(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN)
        fake_postiz.cut("DELETE /posts", "received")

        assert refused(replace, old) == "unreachable"
        assert [fake_postiz.text_of(post) for post in fake_postiz.posts] == [old.content]

    def test_a_deletion_with_a_lost_answer_counts(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN)
        fake_postiz.cut("DELETE /posts", "handled")

        assert replace(old).status == "draft"
        assert [fake_postiz.text_of(post) for post in fake_postiz.posts] == ["Beter"]

    def test_an_unknown_outcome_is_found_and_replaced(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [old] = send(make_clip(), LINKEDIN)
        assert old.error_code == "unknown_outcome"

        replace(old)

        assert [fake_postiz.text_of(post) for post in fake_postiz.posts] == ["Beter"]

    def test_what_stays_unknown_needs_the_user(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "received")
        [old] = send(make_clip(), LINKEDIN)

        assert refused(replace, old) == "unknown_outcome"
        assert fake_postiz.posts == []
        assert replace(old, "unknown_outcome").status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_deleted_in_postiz_needs_the_user(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN)
        fake_postiz.posts.clear()

        assert refused(replace, old) == "remote_missing"
        assert replace(old, "remote_missing").status == "draft"

    def test_never_what_is_online(self, fake_postiz: FakePostiz) -> None:
        [old] = send(make_clip(), LINKEDIN, mode="schedule")
        fake_postiz.posts[0]["state"] = "PUBLISHED"

        assert refused(replace, old) == "already_published"
        assert len(fake_postiz.posts) == 1

    @pytest.mark.parametrize("mode", ["now", "schedule"])
    def test_never_what_is_going_online(self, fake_postiz: FakePostiz, mode: str) -> None:
        plan = {"scheduled_at": later(seconds=90)} if mode == "schedule" else {}
        [old] = send(make_clip(), LINKEDIN, mode=mode, **plan)

        assert refused(replace, old) == "being_published"
        assert service.get(old.id).status == "scheduled"
        assert len(fake_postiz.posts) == 1

    def test_keeps_the_clip_and_the_channel(self) -> None:
        [old] = send(make_clip(), LINKEDIN)
        other = [{"clip_id": old.clip_id, **INSTAGRAM, "content": "Beter"}]

        assert refused(replace, old, items=other) == "invalid_request"

    def test_a_changed_clip_is_uploaded_again(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        [old] = send(clip, LINKEDIN)
        store.update_clip(clip.id, start_s=10, end_s=20, user_trimmed=True)

        assert replace(old).status == "draft"
        assert fake_postiz.count("POST /upload") == 2


class TestRefresh:
    def test_a_draft_that_was_planned_in_postiz(self, fake_postiz: FakePostiz) -> None:
        [draft] = send(make_clip(), LINKEDIN)
        planned = later(days=5)
        fake_postiz.posts[0] |= {"state": "QUEUE", "publishDate": planned}

        service.ask_postiz()

        found = service.get(draft.id)
        assert (found.status, found.scheduled_at) == ("scheduled", planned)

    def test_takes_over_what_happened_in_postiz(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="schedule")
        moved = later(days=3)
        link = "https://youtu.be/abc"
        fake_postiz.posts[0] |= {"state": "PUBLISHED", "releaseURL": link, "publishDate": moved}

        service.ask_postiz()

        now = service.get(sent.id)
        assert (now.status, now.remote_url, now.scheduled_at) == ("published", link, moved)

    def test_does_not_accept_a_strange_link(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts[0] |= {"state": "PUBLISHED", "releaseURL": "javascript:alert(1)"}

        service.ask_postiz()

        assert service.get(sent.id).remote_url is None

    def test_resolves_an_unknown_outcome(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())

        service.ask_postiz()

        found = service.get(sent.id)
        assert (found.status, found.error_code) == ("draft", None)

    def test_a_post_moved_to_an_earlier_day_is_found(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="schedule", scheduled_at=later(days=40))
        fake_postiz.posts[0] |= {"state": "PUBLISHED", "publishDate": later(days=-8)}
        publish_store.update(sent.id, created_at=later(days=-10))

        service.ask_postiz()

        assert service.get(sent.id).status == "published"

    def test_a_repeating_post_keeps_its_first_date(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="schedule")
        fake_postiz.posts[0]["intervalInDays"] = 7

        service.ask_postiz()

        assert service.get(sent.id).scheduled_at == sent.scheduled_at

    def test_does_not_undo_what_happened_meanwhile(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        [sent] = send(make_clip())
        real = refresh.fetch_posts

        def slow(*args: Any) -> Any:
            posts = real(*args)
            publish_store.update(sent.id, status="failed", error_code="platform_failed")
            return posts

        monkeypatch.setattr(refresh, "fetch_posts", slow)
        service.ask_postiz()

        assert service.get(sent.id).error_code == "platform_failed"

    def test_asks_nothing_when_nothing_can_change(self, fake_postiz: FakePostiz) -> None:
        service.ask_postiz()

        assert fake_postiz.count("GET /posts") == 0


@pytest.mark.parametrize("failures", [1, 2, 3])
def test_a_database_error_does_not_leave_anything_stuck(
    fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch, failures: int
) -> None:
    real = publish_store.update
    left = [failures]

    def update(publication_id: str, **values: Any) -> None:
        if left[0]:
            left[0] -= 1
            raise sqlite3.OperationalError("database is locked")
        real(publication_id, **values)

    monkeypatch.setattr(publish_store, "update", update)
    sent = send(make_clip(), YOUTUBE, INSTAGRAM, LINKEDIN)

    assert all(p.status in ("failed", "draft") for p in sent)
    assert sent[-1].status == "draft"
    for publication in sent:
        if publication.status == "failed":
            assert retry(publication).status == "draft"
    assert len(fake_postiz.posts) == 3
    assert one_per_channel(fake_postiz)


def test_a_publication_is_only_blocked_for_the_account_that_is_full(
    fake_postiz: FakePostiz,
) -> None:
    fake_postiz.limit = 0
    [sent] = send(make_clip())
    assert sent.error_code == "rate_limited"

    fake_postiz.limit = None
    fake_postiz.key = "another-key-0123456789"
    config.set_secret("postiz_api_key", fake_postiz.key, fake_postiz.address)

    assert retry(sent).status == "draft"


def test_every_test_channel_has_an_id() -> None:
    assert len({channel["id"] for channel in CHANNELS}) == len(CHANNELS)


def test_progress_is_gone_after_sending() -> None:
    [sent] = send(make_clip())

    assert sender.progress(sent.id) is None
    assert Sender().progress(sent.id) is None
