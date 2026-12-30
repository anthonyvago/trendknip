"""Sending to Postiz: every failure point, and never a post twice."""

from __future__ import annotations

import json
import os
import subprocess
import sys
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

from trendknip import db, paths
from trendknip.db import publish_store, store
from trendknip.db.models import Clip
from trendknip.db.publish_store import Publication
from trendknip.publish import exports, matching, service
from trendknip.publish.errors import PublishError
from trendknip.publish.sender import Sender, sender
from trendknip.publish.validation import PublishRequest

pytestmark = pytest.mark.usefixtures("initialised_db", "fake_postiz")


def send(clip: Clip, *channels: dict[str, Any], **options: Any) -> list[Publication]:
    created = service.publish(PublishRequest(**request(clip, *channels, **options)))
    assert all(p.status == "pending" for p in created)
    sender.wait()
    return [service.get(p.id) for p in created]


def retry(publication: Publication, *, confirmed: bool = False) -> Publication:
    service.retry(publication.id, confirmed=confirmed)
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

    def test_clips_without_export_are_rendered_first(
        self, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(exports, "render", add_export)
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

        # Confirmed: it goes out now.
        sent = retry(failed, confirmed=True)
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
        assert refused(service.retry, sent.id, confirmed=True) == "unreachable"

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
        service.calendar(None, None, ask_postiz=True)
        gone = service.get(sent.id)
        assert (gone.status, gone.error_code) == ("failed", "remote_missing")

        assert retry(gone).status == "draft"
        assert len(fake_postiz.posts) == 1

    def test_another_account_does_not_make_posts_look_absent(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())
        [scheduled] = send(make_clip(), mode="schedule")
        channels, fake_postiz.channels = fake_postiz.channels, []

        assert refused(service.retry, sent.id) == "unknown_outcome"
        assert refused(service.remove, scheduled.id) == "unknown_outcome"
        service.calendar(None, None, ask_postiz=True)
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

    assert retry(sent, confirmed=True).status == "draft"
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
                    "TRENDKNIP_SECRET_POSTIZ_API_KEY": KEY,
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
        service.calendar(None, None, ask_postiz=True)
        failed = service.get(sent.id)
        assert (failed.error_code, failed.error) == ("platform_failed", "Video too short")

        assert retry(failed).status == "draft"
        assert [post["state"] for post in fake_postiz.posts] == ["DRAFT"]

    def test_a_post_that_may_be_online_needs_a_confirmation(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts[0] |= {
            "state": "ERROR",
            "error": "Your post was sent to Tiktok, but we couldn't confirm it was published.",
        }
        service.calendar(None, None, ask_postiz=True)
        assert service.get(sent.id).error_code == "unknown_outcome"

        assert refused(service.retry, sent.id) == "unknown_outcome"
        assert len(fake_postiz.posts) == 1
        assert retry(sent, confirmed=True).status == "draft"

    def test_only_after_a_failure(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())

        assert refused(service.retry, sent.id) == "not_failed"
        assert refused(service.retry, "nothing") == "not_found"

    def test_not_while_sending(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        publish_store.update(sent.id, status="pending")

        assert refused(service.retry, sent.id) == "busy"
        assert refused(service.remove, sent.id) == "busy"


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
        service.calendar(None, None, ask_postiz=True)

        service.remove(sent.id)

        assert fake_postiz.count("DELETE /posts") == 0
        assert publish_store.list_all() == []

    @pytest.mark.parametrize("status", [404, 500])
    def test_already_gone_in_postiz(self, fake_postiz: FakePostiz, status: int) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts.clear()
        fake_postiz.answer("DELETE /posts", status, {"message": "Post not found"}, phase="received")

        service.remove(sent.id)

        assert publish_store.list_all() == []

    def test_a_failed_removal_keeps_the_record(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.answer("DELETE /posts", 500, {}, phase="received")
        assert refused(service.remove, sent.id) == "postiz_error"
        assert service.get(sent.id).status == "draft"

        fake_postiz.answer("DELETE /posts", 500, {}, phase="received")
        service.remove(sent.id, confirmed=True)
        assert publish_store.list_all() == []

    def test_an_unknown_outcome_is_looked_up_first(
        self, fake_postiz: FakePostiz, settled: None
    ) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())

        service.remove(sent.id)

        assert fake_postiz.posts == []


class TestRefresh:
    def test_takes_over_what_happened_in_postiz(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip(), mode="schedule")
        moved = later(days=3)
        link = "https://youtu.be/abc"
        fake_postiz.posts[0] |= {"state": "PUBLISHED", "releaseURL": link, "publishDate": moved}

        service.calendar(None, None, ask_postiz=True)

        now = service.get(sent.id)
        assert (now.status, now.remote_url, now.scheduled_at) == ("published", link, moved)

    def test_does_not_accept_a_strange_link(self, fake_postiz: FakePostiz) -> None:
        [sent] = send(make_clip())
        fake_postiz.posts[0] |= {"state": "PUBLISHED", "releaseURL": "javascript:alert(1)"}

        service.calendar(None, None, ask_postiz=True)

        assert service.get(sent.id).remote_url is None

    def test_resolves_an_unknown_outcome(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.cut("POST /posts", "handled")
        fake_postiz.cut("GET /posts", "received")
        [sent] = send(make_clip())

        service.calendar(None, None, ask_postiz=True)

        found = service.get(sent.id)
        assert (found.status, found.error_code) == ("draft", None)

    def test_asks_nothing_when_nothing_can_change(self, fake_postiz: FakePostiz) -> None:
        service.calendar(None, None, ask_postiz=True)

        assert fake_postiz.count("GET /posts") == 0


def test_every_test_channel_has_an_id() -> None:
    assert len({channel["id"] for channel in CHANNELS}) == len(CHANNELS)


def test_progress_is_gone_after_sending() -> None:
    [sent] = send(make_clip())

    assert sender.progress(sent.id) is None
    assert Sender().progress(sent.id) is None
