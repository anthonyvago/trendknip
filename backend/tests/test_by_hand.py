"""Posting without Postiz: texts to copy, and saying that a clip is online."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from publish_fixtures import add_export, later, make_clip, rights

from trendknip import app as app_module
from trendknip.db import connection, results_store, rights_store, store, texts_store
from trendknip.db.models import Clip

BY = "Bron: Kanaal, CC BY"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def clip_with_texts() -> Clip:
    return make_clip(title="Vertrouwen", description="Kijk hier", hashtags=["klanten"])


def path(clip: Clip, platform: str = "youtube") -> str:
    return f"/api/publish/texts/{clip.id}/{platform}"


def post(client: TestClient, clip: Clip, platform: str = "youtube", **delta: float):
    moment = later(**(delta or {"seconds": 0}))
    payload = {"clip_id": clip.id, "platform": platform, "posted_at": moment}
    return client.post("/api/publish/by-hand", json=payload)


def calendar(client: TestClient) -> list[dict]:
    return client.get("/api/publish/calendar").json()


class TestTexts:
    def test_complete_with_credit_and_hashtags(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(rights_store, "get", lambda _: rights("creative_commons", BY))
        clip = clip_with_texts()

        youtube = client.get(path(clip)).json()
        assert youtube == {
            "title": "Vertrouwen",
            "content": f"Kijk hier\n\n{BY}\n\n#klanten",
            "edited": False,
            "attribution": BY,
            "title_limit": 100,
            "text_limit": 5000,
        }
        tiktok = client.get(path(clip, "tiktok")).json()
        assert (tiktok["title"], tiktok["title_limit"]) == ("", None)
        assert tiktok["content"].startswith("Vertrouwen\n\nKijk hier")

    def test_changes_are_remembered_per_platform(self, client: TestClient) -> None:
        clip = clip_with_texts()
        mine = {"title": "Mijn titel", "content": "Mijn tekst"}
        assert client.put(path(clip), json=mine).json()["edited"] is True

        again = client.get(path(clip)).json()
        assert (again["title"], again["content"]) == ("Mijn titel", "Mijn tekst")
        assert client.get(path(clip, "tiktok")).json()["edited"] is False
        assert client.delete(path(clip)).json()["title"] == "Vertrouwen"
        assert client.get(path(clip)).json()["edited"] is False

    def test_unknown(self, client: TestClient) -> None:
        assert client.get("/api/publish/texts/nope/youtube").status_code == 404
        assert client.get(path(make_clip(), "threads")).status_code == 422
        bad = {"title": "\x00", "content": ""}
        assert client.put(path(make_clip()), json=bad).status_code == 422


class TestPosted:
    def test_is_in_the_calendar_and_the_results(self, client: TestClient) -> None:
        clip = clip_with_texts()
        client.put(path(clip), json={"title": "Mijn titel", "content": "Mijn tekst"})

        assert post(client, clip, days=-3).status_code == 201

        [shown] = calendar(client)
        assert (shown["status"], shown["channel_name"], shown["title"], shown["content"]) == (
            "published",
            "YouTube",
            "Mijn titel",
            "Mijn tekst",
        )
        [channel] = client.get("/api/results").json()["channels"]
        assert (channel["channel_id"], channel["channel_name"]) == ("", "")
        assert [row["published_at"] for row in channel["rows"]] == [shown["scheduled_at"]]

    def test_the_date_can_be_corrected(self, client: TestClient) -> None:
        clip = make_clip()
        first = post(client, clip, days=-1).json()
        assert post(client, clip, days=-2).json()["id"] == first["id"]
        post(client, clip, "tiktok")

        assert [p["provider"] for p in calendar(client)] == ["youtube", "tiktok"]

    def test_can_be_taken_back(self, client: TestClient) -> None:
        posted = post(client, make_clip()).json()

        assert client.delete(f"/api/publish/{posted['id']}?local_only=true").status_code == 204
        assert calendar(client) == []

    def test_needs_a_file_and_a_moment_that_was(self, client: TestClient) -> None:
        early = post(client, make_clip(), days=1)
        no_file = post(client, make_clip(exported=False))

        assert (early.status_code, early.json()["detail"]["code"]) == (422, "date_in_future")
        assert (no_file.status_code, no_file.json()["detail"]["code"]) == (409, "not_exported")

    def test_says_when_the_clip_changed_since(self, client: TestClient) -> None:
        clip = make_clip()
        posted = post(client, clip).json()
        assert calendar(client)[0]["clip_changed"] is False

        store.update_clip(clip.id, start_s=0, end_s=12)
        add_export(clip.id)

        assert calendar(client)[0]["clip_changed"] is True
        assert client.get(f"/api/publish/{posted['id']}").json()["clip_changed"] is True

    def test_the_figures_are_about_the_file_of_that_moment(self, client: TestClient) -> None:
        clip = make_clip()
        with connection() as conn:
            old = (datetime.now(UTC) - timedelta(days=9)).isoformat(timespec="seconds")
            conn.execute("UPDATE exports SET created_at = ?", (old,))
        store.update_clip(clip.id, start_s=0, end_s=12)
        add_export(clip.id)
        post(client, clip, days=-5)
        payload = {"clip_id": clip.id, "channel_id": "", "figures": {"views": 3}}
        assert client.put("/api/results", json=payload).status_code == 204

        [result] = results_store.list_all()
        assert result.traits.duration_s == 30
        [channel] = client.get("/api/results").json()["channels"]
        assert channel["rows"][0]["published_at"] is not None

    def test_goes_with_the_texts_of_the_project(self, client: TestClient) -> None:
        clip = make_clip()
        client.put(path(clip), json={"title": "x", "content": "y"})
        job = store.get_job(clip.job_id)
        assert job is not None

        assert client.delete(f"/api/sources/{job.source_id}").status_code == 204
        assert texts_store.get(clip.id, "youtube") is None
