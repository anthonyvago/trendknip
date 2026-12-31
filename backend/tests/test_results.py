"""Figures from YouTube Studio, and what they say about the user's own clips."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from random import Random

import pytest
from fake_postiz import FakePostiz
from fastapi.testclient import TestClient
from helpers import make_client
from publish_fixtures import LINKEDIN, YOUTUBE, add_export, make_clip, request

from trendknip import app as app_module
from trendknip.db import connection, results_store, store
from trendknip.db.models import Clip, ClipEdit, TitleCard, Traits, Voice, VoicePart
from trendknip.db.results_store import Figures, Result
from trendknip.jobs import traits as traits_module
from trendknip.pipeline import pauses
from trendknip.pipeline.branding import Branding
from trendknip.pipeline.pauses import Found, Pause
from trendknip.publish.learning import Comparison, chance_of, compare, filled
from trendknip.publish.sender import sender

PLAIN = Traits(
    opens_with_question=False,
    opens_well=True,
    duration_s=30,
    pauses_cut=False,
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

    def test_a_clip_the_user_marked_has_no_score(self, client: TestClient) -> None:
        for provider in ("own", "quick"):
            put(client, make_clip(provider=provider, score=0), "", views=3)

        assert [r.traits.score for r in results_store.list_all()] == [None, 0]

    def test_the_voice_of_the_user(self, client: TestClient) -> None:
        def with_part(place: str, at_s: float = 0.0) -> Traits:
            clip = make_clip(exported=False)
            part = VoicePart("r", place, 2.0, at_s)  # type: ignore[arg-type]
            store.upsert_clip_edit(ClipEdit(clip.id, voice=Voice([part])))
            add_export(clip.id)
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


def known(clip: Clip) -> Traits:
    return next(r.traits for r in results_store.list_all() if r.clip_id == clip.id)


def change(clip: Clip) -> None:
    """Shorter, and with text on screen."""
    store.update_clip(clip.id, start_s=0, end_s=12)
    store.upsert_clip_edit(ClipEdit(clip.id, title_card=TitleCard("start")))


def as_from_before(clip: Clip) -> None:
    with connection() as conn:
        conn.execute("UPDATE exports SET traits_json = '{}' WHERE clip_id = ?", (clip.id,))


class TestWhatPeopleSaw:
    def test_a_change_after_publishing_does_not_count(
        self, client: TestClient, fake_postiz: FakePostiz
    ) -> None:
        clip = publish(client, fake_postiz, YOUTUBE)
        change(clip)
        add_export(clip.id)
        put(client, clip, views=3)

        assert (known(clip).duration_s, known(clip).text_on_screen) == (30, False)

    def test_a_new_post_of_the_changed_clip(
        self, client: TestClient, fake_postiz: FakePostiz
    ) -> None:
        clip = publish(client, fake_postiz, YOUTUBE)
        put(client, clip, views=3)
        change(clip)
        with connection() as conn:
            conn.execute("UPDATE publications SET export_id = ?", (add_export(clip.id).id,))
        put(client, clip, views=9)

        assert (known(clip).duration_s, known(clip).text_on_screen) == (12, True)

    def test_uploaded_by_hand_it_is_the_latest_export_before_the_figures(
        self, client: TestClient
    ) -> None:
        clip = make_clip()
        change(clip)
        put(client, clip, "", views=3)
        assert known(clip).duration_s == 30

        add_export(clip.id)
        put(client, clip, "", views=9)
        assert known(clip).duration_s == 30

    def test_an_older_export_of_a_clip_that_did_not_change(self, client: TestClient) -> None:
        clip = make_clip()
        as_from_before(clip)
        put(client, clip, "", views=3)

        assert (known(clip).duration_s, known(clip).text_on_screen) == (30, False)

    def test_an_older_export_of_a_clip_that_did(self, client: TestClient) -> None:
        clip = make_clip(score=70)
        as_from_before(clip)
        change(clip)
        put(client, clip, "", views=3)

        # The score is about what the app found. The rest is not known any more.
        assert known(clip) == Traits(score=70, made_at=known(clip).made_at)
        assert known(clip).made_at is not None

    def test_pauses_only_count_when_something_was_cut(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def cut(mode: str, *found: Pause) -> bool | None:
            monkeypatch.setattr(pauses, "of_job", lambda _: Found(pauses=found))
            clip = make_clip(end_word=9)
            edit = ClipEdit(clip.id, pauses=mode)  # type: ignore[arg-type]
            return traits_module.of_export(clip, edit, Branding()).pauses_cut

        short, long = Pause(4, 4.5, 3, False), Pause(8, 10, 5, True)
        assert cut("long", short, long) is True
        assert cut("keep", short, long) is False
        # Chosen, but the only pause is too short to cut.
        assert cut("long", short) is False
        assert cut("all") is None


def result(viewed: float | None, **traits: object) -> Result:
    figures = Figures(viewed_percent=viewed, average_percent=viewed)
    return Result("clip", "channel", figures, replace(PLAIN, **traits))  # type: ignore[arg-type]


def verdicts(results: list[Result]) -> dict[str, str]:
    return {c.subject: c.verdict for c in compare(results)}


def compared(results: list[Result], subject: str) -> Comparison:
    return next(c for c in compare(results) if c.subject == subject)


class TestComparing:
    def test_nineteen_clips_are_too_few(self) -> None:
        results = [result(90, opens_with_question=True)] * 10 + [result(20)] * 9

        assert set(verdicts(results).values()) == {"too_few"}

    def test_five_questions_are_too_few(self) -> None:
        results = [result(95, opens_with_question=True)] * 5 + [result(v) for v in range(20, 55)]

        assert verdicts(results)["question"] == "too_few"

    def test_a_clear_difference(self) -> None:
        questions = [result(70 + v, opens_with_question=True) for v in range(9)]
        others = [result(40 + v) for v in range(11)]

        found = compared(questions + others, "question")

        assert (found.verdict, found.first_median, found.second_median) == ("first", 74, 45)
        assert found.older is None

    def test_an_outlier_does_not_decide(self) -> None:
        questions = [result(v, opens_with_question=True) for v in [*range(46, 55), 100]]
        others = [result(v) for v in range(45, 55)]

        assert verdicts(questions + others)["question"] == "unclear"

    def test_all_the_same_says_nothing(self) -> None:
        results = [result(50, pauses_cut=index % 2 == 0) for index in range(20)]

        assert verdicts(results)["pauses"] == "unclear"

    def test_numbers_are_split_in_the_middle(self) -> None:
        results = [result(90 - s, duration_s=s) for s in range(10, 70, 3)]

        found = compared(results, "length")

        assert (found.verdict, found.split) == ("first", 38.5)

    def test_clips_without_a_score_only_count_for_the_rest(self) -> None:
        scored = [result(40 + s, score=s) for s in range(10, 30)]
        marked = [result(95, score=None, opens_with_question=True)] * 10

        found = compared(scored + marked, "score")
        question = compared(scored + marked, "question")

        assert (found.first_count, found.second_count) == (10, 10)
        assert (found.verdict, found.split) == ("second", 19.5)
        assert (question.verdict, question.first_count) == ("first", 10)

    def test_clips_of_which_a_trait_is_not_known_do_not_count_for_it(self) -> None:
        with_intro = [result(90, opens_well=None, own_voice=True)] * 10
        others = [result(40 + v, own_voice=False) for v in range(10)]
        older = [result(10, own_voice=None)] * 10

        voice = compared(with_intro + others + older, "voice")
        opening = compared(with_intro + others + older, "opening")

        assert (voice.verdict, voice.first_count, voice.second_count) == ("first", 10, 10)
        assert (opening.first_count, opening.second_count) == (20, 0)

    def test_clips_without_the_figure_do_not_count(self) -> None:
        results = [result(None)] * 30 + [result(50)] * 3

        assert set(verdicts(results).values()) == {"too_few"}
        assert filled(results) == 3

    def test_only_looks_again_after_ten_more_clips(self) -> None:
        results = [result(50 + v % 7, opens_with_question=v % 2 == 0) for v in range(20)]
        more = [result(95, opens_with_question=True)] * 9

        assert compare(results + more) == compare(results)
        assert compare(results + more + more[:1]) != compare(results)

    def test_says_when_one_kind_is_older(self) -> None:
        """For example because the app changed what it does by itself."""

        def made(month: int, cut: bool) -> Result:
            return result(50, pauses_cut=cut, made_at=f"2026-{month:02}-01T00:00:00+00:00")

        old, new = [made(m, False) for m in range(1, 7)] * 2, [made(m, True) for m in range(6, 13)]
        mixed = [made(m, m % 2 == 0) for m in range(1, 13)] * 2

        assert compared(old + new + new[:1], "pauses").older == "second"
        assert compared(mixed, "pauses").older is None

    def test_chance_seldom_gives_a_clear_difference(self) -> None:
        """Seven traits that make no difference, and a look at 20, 30 ... 100 clips."""
        random = Random(5)

        def meaningless() -> Result:
            yes = [random.random() < 0.5 for _ in range(5)]
            traits = Traits(
                opens_with_question=yes[0],
                opens_well=yes[1],
                pauses_cut=yes[2],
                text_on_screen=yes[3],
                own_voice=yes[4],
                duration_s=random.uniform(10, 90),
                score=random.randrange(100),
            )
            viewed, average = (round(random.gauss(65, 12), 1) for _ in range(2))
            return Result(
                "clip",
                "channel",
                Figures(viewed_percent=viewed, average_percent=average),
                traits,
            )

        def ever_clear() -> bool:
            results = [meaningless() for _ in range(100)]
            return any(
                {"first", "second"} & set(verdicts(results[:count]).values())
                for count in range(20, 101, 10)
            )

        # Expected: 2 of 100.
        assert sum(ever_clear() for _ in range(100)) <= 7

    def test_chance_is_close_to_the_exact_value(self) -> None:
        # All five below all five: 2 of the 252 orders are this extreme.
        assert chance_of([1, 2, 3, 4, 5], [6, 7, 8, 9, 10]) == pytest.approx(2 / 252, abs=0.005)
