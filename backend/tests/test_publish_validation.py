"""Every problem that has to be found before an upload."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fake_postiz import FakePostiz
from publish_fixtures import (
    INSTAGRAM,
    LINKEDIN,
    TIKTOK,
    YOUTUBE,
    add_export,
    later,
    make_clip,
    request,
    rights,
)

from trendknip.db import publish_store, rights_store, store
from trendknip.db.models import Clip, ClipEdit
from trendknip.publish import service
from trendknip.publish.providers import text_length
from trendknip.publish.sender import sender
from trendknip.publish.validation import PublishRequest, find_problems

pytestmark = pytest.mark.usefixtures("initialised_db", "fake_postiz")

BY = "Bron: Kanaal, https://youtu.be/abc, CC BY"


def problems(clip: Clip, *channels: dict[str, Any], **options: Any) -> list[tuple[int, str, str]]:
    found = find_problems(PublishRequest(**request(clip, *channels, **options)), service.channels())
    return [(p.index, p.field, p.code) for p in found]


def test_a_good_request_has_no_problems() -> None:
    assert problems(make_clip(), YOUTUBE, INSTAGRAM, TIKTOK, LINKEDIN, mode="schedule") == []


class TestClip:
    @pytest.mark.parametrize("status", ["candidate", "discarded"])
    def test_must_be_approved(self, status: str) -> None:
        assert problems(make_clip(status=status)) == [(0, "clip_id", "clip_not_approved")]

    def test_must_exist(self) -> None:
        assert problems(Clip(id="gone", job_id="x", start_s=0, end_s=1)) == [
            (0, "clip_id", "clip_not_approved")
        ]

    def test_must_be_exported(self) -> None:
        assert problems(make_clip(exported=False, source_kept=False)) == [
            (0, "clip_id", "not_exported")
        ]

    def test_is_exported_first_when_the_source_is_still_there(self) -> None:
        assert problems(make_clip(exported=False)) == []

    def test_a_deleted_file_does_not_count(self) -> None:
        clip = make_clip(source_kept=False)
        Path(store.list_exports(clip.id)[0].path).unlink()

        assert problems(clip) == [(0, "clip_id", "not_exported")]

    @pytest.mark.parametrize("change", ["trim", "words"])
    def test_an_export_from_before_a_change_does_not_count(self, change: str) -> None:
        clip = make_clip(source_kept=False)
        if change == "trim":
            store.update_clip(clip.id, start_s=10, end_s=20, user_trimmed=True)
        else:
            store.upsert_clip_edit(ClipEdit(clip_id=clip.id, word_edits={0: "nieuw"}))

        assert problems(clip) == [(0, "clip_id", "not_exported")]

        add_export(clip.id)
        assert problems(clip) == []

    def test_size_limit(self) -> None:
        assert problems(make_clip(size=1024**3 + 1)) == [(0, "clip_id", "file_too_large")]


class TestRights:
    @pytest.fixture(autouse=True)
    def _rights(self, monkeypatch: pytest.MonkeyPatch, fake_postiz: FakePostiz) -> None:
        self.current: Any = None
        monkeypatch.setattr(rights_store, "get", lambda _: self.current)

    def test_are_required(self) -> None:
        assert problems(make_clip()) == [(0, "clip_id", "rights_required")]

    def test_the_users_own_video_needs_nothing_more(self) -> None:
        self.current = rights("own")

        assert problems(make_clip()) == []

    @pytest.mark.parametrize("basis", ["permission", "creative_commons"])
    def test_material_of_others_needs_an_own_contribution(self, basis: str) -> None:
        self.current = rights(basis, BY)
        channel = {**LINKEDIN, "content": f"Tekst\n\n{BY}"}
        missing = (-1, "own_contribution", "own_contribution_required")

        assert problems(make_clip(), channel) == [missing]
        assert problems(make_clip(), channel, own_contribution="  ") == [missing]
        assert problems(make_clip(), channel, own_contribution="Commentaar") == []

    @pytest.mark.parametrize("content", ["Tekst", "Tekst.", "Bron: Kanaal"])
    def test_creative_commons_needs_the_stored_attribution_in_the_text(self, content: str) -> None:
        self.current = rights("creative_commons", BY)
        # What the request says about it does not count.
        channel = {**LINKEDIN, "content": content, "attribution": "."}

        assert problems(make_clip(), channel, own_contribution="Commentaar") == [
            (0, "attribution", "attribution_required")
        ]

    def test_creative_commons_without_a_stored_attribution_is_refused(self) -> None:
        self.current = rights("creative_commons")

        assert problems(make_clip(), own_contribution="Commentaar") == [
            (0, "attribution", "attribution_required")
        ]

    def test_an_attribution_youtube_cannot_show_exactly(self) -> None:
        self.current = rights("creative_commons", "Bron: <Kanaal>")
        channel = {**YOUTUBE, "content": "Tekst\n\nBron: Kanaal"}

        assert problems(make_clip(), channel, own_contribution="Commentaar") == []

    @pytest.mark.parametrize(
        ("channel", "name", "value"),
        [(INSTAGRAM, "post_type", "story"), (TIKTOK, "content_posting_method", "UPLOAD")],
    )
    def test_not_where_the_text_does_not_arrive(
        self, channel: dict[str, Any], name: str, value: str
    ) -> None:
        settings = {**channel["settings"], name: value}
        channel = {**channel, "content": f"Tekst {BY}", "settings": settings}
        assert problems(make_clip(), channel) == [(0, "clip_id", "rights_required")]

        self.current = rights("own")
        assert problems(make_clip(), channel) == []

        self.current = rights("creative_commons", BY)
        assert problems(make_clip(), channel, own_contribution="Commentaar") == [
            (0, f"settings.{name}", "attribution_not_shown")
        ]

    def test_agreed_attribution_is_required_too(self) -> None:
        self.current = rights("permission", "Met dank aan Kanaal")

        assert problems(make_clip(), own_contribution="Commentaar") == [
            (0, "attribution", "attribution_required")
        ]


class TestTexts:
    def test_length_is_counted_like_postiz_does(self) -> None:
        assert text_length("ab") == 2
        assert text_length("👍") == 2

    @pytest.mark.parametrize(
        ("channel", "limit"),
        [(YOUTUBE, 5000), (INSTAGRAM, 2200), (TIKTOK, 2000), (LINKEDIN, 3000)],
    )
    def test_text_limit(self, channel: dict[str, Any], limit: int) -> None:
        clip = make_clip()

        assert problems(clip, {**channel, "content": "x" * limit}) == []
        assert problems(clip, {**channel, "content": "x" * (limit - 1) + "👍"}) == [
            (0, "content", "text_too_long")
        ]

    @pytest.mark.parametrize(
        ("title", "code"),
        [("", "title_required"), ("  ", "title_required"), ("x" * 101, "title_too_long")]
        + [("a > b", "forbidden_characters")],
    )
    def test_youtube_title(self, title: str, code: str) -> None:
        assert problems(make_clip(), {**YOUTUBE, "title": title}) == [(0, "title", code)]

    def test_a_youtube_title_counts_an_emoji_once(self) -> None:
        assert problems(make_clip(), {**YOUTUBE, "title": "👍" * 100}) == []

    def test_youtube_refuses_angle_brackets(self) -> None:
        assert problems(make_clip(), {**YOUTUBE, "content": "ik <3 dit"}) == [
            (0, "content", "forbidden_characters")
        ]


class TestSettings:
    @pytest.mark.parametrize(
        ("channel", "name", "value"),
        [
            (YOUTUBE, "type", "secret"),
            (INSTAGRAM, "post_type", None),
            (TIKTOK, "privacy_level", ""),
            (TIKTOK, "duet", 1),
            (TIKTOK, "comment", "true"),
        ],
    )
    def test_invalid_value(self, channel: dict[str, Any], name: str, value: Any) -> None:
        settings = {**channel["settings"], name: value}

        assert problems(make_clip(), {**channel, "settings": settings}) == [
            (0, f"settings.{name}", "setting_required")
        ]

    def test_every_missing_setting_is_named(self) -> None:
        found = problems(make_clip(), {**TIKTOK, "settings": {}})

        assert {field for _, field, _ in found} == {f"settings.{n}" for n in TIKTOK["settings"]}


class TestChannel:
    @pytest.mark.parametrize(
        ("channel", "code"),
        [
            ("ch-expired", "channel_disabled"),
            ("ch-gone", "channel_disabled"),
            ("ch-threads", "channel_unsupported"),
        ],
    )
    def test_cannot_be_used(self, channel: str, code: str) -> None:
        assert problems(make_clip(), {"integration_id": channel}) == [(0, "integration_id", code)]

    def test_disabled(self, fake_postiz: FakePostiz) -> None:
        fake_postiz.channels[3]["disabled"] = True

        assert problems(make_clip()) == [(0, "integration_id", "channel_disabled")]


class TestDate:
    def test_a_plan_needs_a_date_in_the_future(self) -> None:
        clip = make_clip()

        assert problems(clip, mode="schedule", scheduled_at=None) == [
            (-1, "scheduled_at", "date_required")
        ]
        assert problems(clip, mode="schedule", scheduled_at=later(minutes=-1)) == [
            (-1, "scheduled_at", "date_in_past")
        ]

    @pytest.mark.parametrize("mode", ["schedule", "draft"])
    @pytest.mark.parametrize("moment", ["9999-06-01T00:00:00Z", "9999-12-31T23:59:59-05:00"])
    def test_at_most_a_year_ahead(self, mode: str, moment: str) -> None:
        assert problems(make_clip(), mode=mode, scheduled_at=moment) == [
            (-1, "scheduled_at", "date_too_far")
        ]
        assert problems(make_clip(), mode=mode, scheduled_at=later(days=364)) == []

    def test_every_clip_can_have_its_own(self) -> None:
        clip = make_clip()
        soon, past = {"scheduled_at": later(days=2)}, {"scheduled_at": later(days=-2)}

        assert problems(clip, {**LINKEDIN, **soon}, mode="schedule", scheduled_at=None) == []
        assert problems(
            clip, {**LINKEDIN, **soon}, {**YOUTUBE, **past}, mode="schedule", scheduled_at=None
        ) == [(1, "scheduled_at", "date_in_past")]
        # The rest follows the shared date.
        assert problems(
            clip, {**LINKEDIN, **soon}, YOUTUBE, mode="schedule", scheduled_at=None
        ) == [(-1, "scheduled_at", "date_required")]

    def test_other_modes_need_none(self) -> None:
        assert problems(make_clip(), mode="draft") == []
        assert problems(make_clip(), mode="now", scheduled_at=later(days=-1)) == []


class TestDuplicates:
    def test_within_one_request(self) -> None:
        assert problems(make_clip(), LINKEDIN, LINKEDIN) == [(1, "integration_id", "duplicate")]

    def test_the_same_request_twice(self, fake_postiz: FakePostiz) -> None:
        clip = make_clip()
        payload = PublishRequest(**request(clip))
        service.publish(payload)
        with pytest.raises(service.ValidationFailed) as error:
            service.publish(payload)
        sender.wait()
        with pytest.raises(service.ValidationFailed):
            service.publish(payload)

        assert [p.code for p in error.value.problems] == ["duplicate"]
        assert len(fake_postiz.posts) == 1

    def test_not_next_to_a_doubtful_post(self) -> None:
        clip = make_clip()
        [first] = service.publish(PublishRequest(**request(clip)))
        sender.wait()
        publish_store.update(first.id, status="failed", error_code="unknown_outcome")

        assert problems(clip, {**LINKEDIN, "content": "Heel anders"}) == [
            (0, "integration_id", "duplicate")
        ]

    def test_another_text_is_another_post(self) -> None:
        clip = make_clip()
        service.publish(PublishRequest(**request(clip)))
        sender.wait()

        assert problems(clip, {**LINKEDIN, "content": "Deel twee"}) == []


def test_nothing_is_uploaded_when_there_is_a_problem(fake_postiz: FakePostiz) -> None:
    with pytest.raises(service.ValidationFailed):
        service.publish(
            PublishRequest(**request(make_clip(), LINKEDIN, {"integration_id": "ch-gone"}))
        )

    assert fake_postiz.count("POST /upload") == 0
    assert publish_store.list_all() == []
