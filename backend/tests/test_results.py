"""Figures from YouTube Studio, and what they say about the user's own clips."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest
from fake_postiz import FakePostiz
from fastapi.testclient import TestClient
from helpers import make_client
from publish_fixtures import LINKEDIN, YOUTUBE, make_clip, request

from trendknip import app as app_module
from trendknip.db import results_store, store
from trendknip.db.models import Clip, ClipEdit, Voice, VoicePart
from trendknip.db.results_store import Figures, Result, Traits
from trendknip.publish.learning import chance_of, compare
from trendknip.publish.sender import sender

PLAIN = Traits(
    opens_with_question=False,
    opens_well=True,
    duration_s=30,
    without_pauses=False,
    text_on_screen=False,
    score=50,
)


@pytest.fixture
def client(fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client
        sender.wait()


def publish(client: TestClient, fake_postiz: FakePostiz, *channels: dict) -> Clip:
    clip = make_clip()
    assert client.post("/api/publish", json=request(clip, *channels, mode="now")).is_success
    sender.wait()
    for post in fake_postiz.posts:
        post |= {"state": "PUBLISHED", "releaseURL": "https://www.youtube.com/shorts/x"}
    client.get("/api/publish/calendar?refresh=true")
    return clip


def put(client: TestClient, clip: Clip, channel: str = "ch-youtube", **figures: float) -> int:
    payload = {"clip_id": clip.id, "channel_id": channel, "figures": figures}
    return client.put("/api/results", json=payload).status_code


def channels(client: TestClient) -> dict[str, list[dict]]:
    return {c["channel_id"]: c["rows"] for c in client.get("/api/results").json()["channels"]}


class TestFigures:
    def test_lists_what_is_online_on_youtube(
        self, client: TestClient, fake_postiz: FakePostiz
    ) -> None:
        clip = publish(client, fake_postiz, YOUTUBE, LINKEDIN)

        assert put(client, clip, views=1200, viewed_percent=71.5) == 204

        [row] = channels(client)["ch-youtube"]
        assert (row["clip_id"], row["remote_url"]) == (clip.id, "https://www.youtube.com/shorts/x")
        assert row["figures"] == {
            "views": 1200,
            "engaged_views": None,
            "viewed_percent": 71.5,
            "average_percent": None,
        }

    def test_a_clip_uploaded_by_hand(self, client: TestClient) -> None:
        clip = make_clip()
        assert channels(client) == {}
        store.update_clip(clip.id, status="exported")

        [row] = channels(client)[""]

        assert (row["clip_id"], row["figures"]) == (clip.id, None)

    @pytest.mark.parametrize(
        "figures",
        [{"views": -1}, {"viewed_percent": 101}, {"average_percent": 1001}, {"likes": 3}],
    )
    def test_refuses_impossible_figures(self, client: TestClient, figures: dict) -> None:
        assert put(client, make_clip(), **figures) == 422

    def test_empty_figures_are_forgotten(self, client: TestClient) -> None:
        clip = make_clip()
        put(client, clip, "", views=3)
        put(client, clip, "")

        assert results_store.list_all() == []

    def test_a_later_change_of_the_clip_does_not_rewrite_the_past(self, client: TestClient) -> None:
        clip = make_clip()
        put(client, clip, "", views=3)
        store.update_clip(clip.id, start_s=0, end_s=5)
        put(client, clip, "", views=9)

        [result] = results_store.list_all()
        assert (result.figures.views, result.traits.duration_s) == (9, 30)

    def test_a_clip_the_user_marked_has_no_score(self, client: TestClient) -> None:
        for provider in ("own", "quick"):
            put(client, make_clip(provider=provider, score=0), "", views=3)

        assert [r.traits.score for r in results_store.list_all()] == [None, 0]

    def test_the_voice_of_the_user(self, client: TestClient) -> None:
        def with_part(place: str, at_s: float = 0.0) -> Traits:
            clip = make_clip()
            part = VoicePart("r", place, 2.0, at_s)  # type: ignore[arg-type]
            store.upsert_clip_edit(ClipEdit(clip.id, voice=Voice([part])))
            put(client, clip, "", views=3)
            return next(r.traits for r in results_store.list_all() if r.clip_id == clip.id)

        intro = with_part("before")
        assert intro.own_voice is True
        # The clip opens with the user, and nobody judged that.
        assert (intro.opens_well, intro.opens_with_question) == (None, None)
        assert intro.duration_s == 32

        comment = with_part("over", at_s=3)
        assert comment.own_voice is True
        assert comment.opens_well is not None
        # Its moment is not in the clip, so nobody hears it.
        assert with_part("over", at_s=500).own_voice is False

    def test_go_with_the_project(self, client: TestClient) -> None:
        clip = make_clip()
        put(client, clip, "", views=3)
        job = store.get_job(clip.job_id)
        assert job is not None

        assert client.delete(f"/api/sources/{job.source_id}").status_code == 204
        assert results_store.list_all() == []
        assert put(client, clip, "", views=3) == 404


def result(viewed: float | None, **traits: object) -> Result:
    figures = Figures(viewed_percent=viewed, average_percent=viewed)
    return Result("clip", "channel", figures, replace(PLAIN, **traits))  # type: ignore[arg-type]


def verdicts(results: list[Result]) -> dict[str, str]:
    return {c.subject: c.verdict for c in compare(results)}


class TestComparing:
    def test_nine_clips_are_too_few(self) -> None:
        results = [result(90, opens_with_question=True)] * 5 + [result(20)] * 4

        assert set(verdicts(results).values()) == {"too_few"}

    def test_one_question_is_too_few(self) -> None:
        results = [result(95, opens_with_question=True)] + [result(v) for v in range(20, 40)]

        assert verdicts(results)["question"] == "too_few"

    def test_a_clear_difference(self) -> None:
        questions = [result(v, opens_with_question=True) for v in (72, 75, 78, 80, 83, 85)]
        others = [result(v) for v in (40, 45, 50, 52, 58, 61)]

        found = next(c for c in compare(questions + others) if c.subject == "question")

        assert (found.verdict, found.first_median, found.second_median) == ("first", 79, 51)

    def test_an_outlier_does_not_decide(self) -> None:
        questions = [result(v, opens_with_question=True) for v in (50, 51, 52, 53, 54, 100)]
        others = [result(v) for v in (49, 50, 51, 52, 53, 55)]

        assert verdicts(questions + others)["question"] == "unclear"

    def test_all_the_same_says_nothing(self) -> None:
        results = [result(50, without_pauses=index % 2 == 0) for index in range(20)]

        assert verdicts(results)["pauses"] == "unclear"

    def test_numbers_are_split_in_the_middle(self) -> None:
        results = [result(90 - s, duration_s=s) for s in range(10, 50, 3)]

        found = next(c for c in compare(results) if c.subject == "length")

        assert (found.verdict, found.split) == ("first", 29.5)

    def test_clips_without_a_score_only_count_for_the_rest(self) -> None:
        scored = [result(40 + s, score=s) for s in range(10, 60, 5)]
        marked = [result(95, score=None, opens_with_question=True)] * 6

        found = {c.subject: c for c in compare(scored + marked)}

        assert (found["score"].first_count, found["score"].second_count) == (5, 5)
        assert (found["score"].verdict, found["score"].split) == ("second", 32.5)
        assert (found["question"].verdict, found["question"].first_count) == ("first", 6)

    def test_clips_nobody_judged_do_not_count_for_that_trait(self) -> None:
        with_intro = [result(90, opens_well=None, own_voice=True)] * 6
        others = [result(40 + v, own_voice=False) for v in range(6)]
        # Figures from before the app knew about voices.
        older = [result(10)] * 6

        found = {c.subject: c for c in compare(with_intro + others + older)}

        assert (found["voice"].verdict, found["voice"].first_count) == ("first", 6)
        assert found["voice"].second_count == 6
        assert (found["opening"].first_count, found["opening"].second_count) == (12, 0)

    def test_clips_without_the_figure_do_not_count(self) -> None:
        results = [result(None)] * 30 + [result(50)] * 3

        assert set(verdicts(results).values()) == {"too_few"}

    def test_chance_is_close_to_the_exact_value(self) -> None:
        # All five below all five: 2 of the 252 orders are this extreme.
        assert chance_of([1, 2, 3, 4, 5], [6, 7, 8, 9, 10]) == pytest.approx(2 / 252, abs=0.005)
