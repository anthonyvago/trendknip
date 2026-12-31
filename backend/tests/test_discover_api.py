"""The routes of docs/API.md, "Discover"."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fake_youtube import (
    MUSIC_CHANNEL,
    OWN_CHANNEL,
    REGIONS,
    FakeYouTube,
    error,
    example,
    video_id,
)
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config
from trendknip.db import feed_store, store
from trendknip.db.models import Clip, Job, new_id
from trendknip.discover import planning, youtube
from trendknip.discover.service import feed_service

DISCOVER = "/api/discover"


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, fake_keyring: Any) -> FakeYouTube:
    config.set_secret("youtube_api_key", "AIza-test-key-0123456789")
    fake = example()
    monkeypatch.setattr(youtube, "new_http_client", fake.client)
    return fake


@pytest.fixture
def client(fake: FakeYouTube, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as client:
        yield client


def wait(client: TestClient) -> dict[str, Any]:
    for _ in range(200):
        status = client.get(f"{DISCOVER}/status").json()
        if not status["syncing"]:
            return status
    raise AssertionError("the sync did not end")


def sync(client: TestClient) -> dict[str, Any]:
    assert client.post(f"{DISCOVER}/sync").status_code == 202
    return wait(client)


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


def titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get(f"{DISCOVER}/feed", params=params)
    assert response.status_code == 200
    return [item["title"] for item in response.json()["items"]]


class TestFeed:
    def test_follows_the_settings_and_the_contract(self, client: TestClient) -> None:
        status = sync(client)
        assert status["last_error"] is None
        assert status["last_synced_at"]
        body = client.get(f"{DISCOVER}/feed").json()
        # Live, planned, and shorter than three minutes stay out.
        assert body["total"] == 43
        first = body["items"][0]
        assert first["title"] == "Hoe bouw je een bedrijf met <b>AI</b> & weinig geld?"
        assert first["is_new"] is True
        assert first["mark"] is None
        assert first["url"] == f"https://www.youtube.com/watch?v={video_id('talk')}"
        assert not any("per_hour" in name or "score" in name for name in first)

        client.put("/api/settings", json={"discover": {"hide_live": False}})
        assert "Nu live" in titles(client)
        assert "Korte clip" in titles(client, min_duration_s=0)

    def test_paging(self, client: TestClient) -> None:
        sync(client)
        read: list[str] = []
        cursor = None
        while True:
            params = {"limit": 20} | ({"cursor": cursor} if cursor else {})
            body = client.get(f"{DISCOVER}/feed", params=params).json()
            read += [item["title"] for item in body["items"]]
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert read == titles(client, limit=100)
        assert len(read) == 43

    @pytest.mark.parametrize("cursor", ["x", "e30=", "WzEsMl0=", "WyIyMDI2LTAxLTAxIiwieCJd", "é"])
    def test_a_bad_cursor(self, client: TestClient, cursor: str) -> None:
        response = client.get(f"{DISCOVER}/feed", params={"cursor": cursor})
        assert (response.status_code, code(response)) == (422, "bad_cursor")

    @pytest.mark.parametrize(
        "params",
        [
            {"region": "nl' OR 1=1"},
            {"category": "x"},
            {"language": "%"},
            {"license": "all"},
            {"view": "all"},
            {"days": 0},
            {"limit": 1000},
            {"as_of": "yesterday"},
        ],
    )
    def test_bad_filters_are_refused(self, client: TestClient, params: dict[str, Any]) -> None:
        assert client.get(f"{DISCOVER}/feed", params=params).status_code == 422

    def test_marks(self, client: TestClient) -> None:
        sync(client)
        talk, free = video_id("talk"), video_id("free")
        assert client.put(f"{DISCOVER}/videos/{talk}/mark", json={"state": "saved"}).is_success
        client.put(f"{DISCOVER}/videos/{free}/mark", json={"state": "hidden"})
        assert titles(client, view="hidden") == ["Open documentaire"]
        assert "Open documentaire" not in titles(client)
        client.post(f"{DISCOVER}/seen", json={"video_ids": [talk]})
        assert client.get(f"{DISCOVER}/videos/{talk}").json()["mark"] == "saved"
        client.put(f"{DISCOVER}/videos/{talk}/mark", json={"state": None})
        assert titles(client, view="saved") == []
        assert client.get(f"{DISCOVER}/videos/{talk}").json()["is_new"] is False
        assert client.put(f"{DISCOVER}/videos/bad/mark", json={"state": None}).status_code == 422

    def test_hidden_channels(self, client: TestClient) -> None:
        sync(client)
        address = f"{DISCOVER}/hidden-channels"
        assert client.put(f"{address}/{MUSIC_CHANNEL}").status_code == 204
        assert client.get(address).json() == [
            {"channel_id": MUSIC_CHANNEL, "channel_title": "Muziekkanaal"}
        ]
        assert len(titles(client)) == 1
        assert client.delete(f"{address}/{MUSIC_CHANNEL}").status_code == 204
        assert client.get(address).json() == []

    def test_new_count(self, client: TestClient) -> None:
        before = datetime.now(UTC) - timedelta(minutes=1)
        sync(client)
        address = f"{DISCOVER}/status"
        assert client.get(address, params={"since": before.isoformat()}).json()["new_count"] == 43
        later = (before + timedelta(hours=1)).isoformat()
        assert client.get(address, params={"since": later}).json()["new_count"] == 0
        assert client.get(address).json()["new_count"] == 0

    @pytest.mark.parametrize(
        "filters",
        [
            {},
            {"source": "popular", "min_duration_s": 0},
            {"source": "unknown"},
            {"region": "NL", "license": "creativeCommon"},
            {"category": "1"},
            {"days": 3, "language": "nl"},
        ],
    )
    def test_new_count_follows_the_filters(
        self, client: TestClient, filters: dict[str, Any]
    ) -> None:
        sync(client)
        since = {"since": "2026-01-01T00:00:00Z"}
        count = client.get(f"{DISCOVER}/status", params=since | filters).json()["new_count"]
        assert count == client.get(f"{DISCOVER}/feed", params=filters).json()["total"]


class TestSources:
    def test_the_default_source(self, client: TestClient) -> None:
        client.put("/api/settings", json={"discover": {"region": "BE"}})
        assert client.get(f"{DISCOVER}/sources").json() == [
            {
                "id": "popular",
                "kind": "popular",
                "label": "",
                "enabled": True,
                "own": False,
                "params": {"region": "BE"},
                "last_synced_at": None,
                "last_error": None,
            }
        ]

    def add(self, client: TestClient, kind: str, **params: str) -> Any:
        return client.post(f"{DISCOVER}/sources", json={"kind": kind, "params": params})

    def test_adding_a_topic_fetches_it(self, client: TestClient, fake: FakeYouTube) -> None:
        response = self.add(client, "topic", query=" AI ")
        assert response.status_code == 201
        topic = response.json()
        assert (topic["label"], topic["params"]) == ("AI", {"region": "NL", "query": "AI"})
        wait(client)
        assert titles(client, source=topic["id"])[0] == "AI-nieuws 1"
        assert fake.calls["search"] == 1
        # The same topic again gives the same source, and does not cost a search.
        again = self.add(client, "topic", query="ai")
        assert (again.status_code, again.json()["id"]) == (200, topic["id"])
        wait(client)
        assert fake.calls["search"] == 1
        # Unless it was paused: then it goes on.
        client.patch(f"{DISCOVER}/sources/{topic['id']}", json={"enabled": False})
        resumed = self.add(client, "topic", query="AI")
        assert (resumed.status_code, resumed.json()["enabled"]) == (201, True)
        wait(client)
        assert fake.calls["search"] == 2
        assert code(self.add(client, "topic", query="  ")) == "invalid_source"

    def test_no_region_is_the_region_of_the_settings(self, client: TestClient) -> None:
        assert self.add(client, "popular").json()["id"] == "popular"
        assert self.add(client, "popular", region="NL").json()["id"] == "popular"
        assert self.add(client, "popular", region="US").json()["id"] != "popular"
        first = self.add(client, "topic", query="AI", region="NL").json()["id"]
        assert self.add(client, "topic", query="AI").json()["id"] == first
        wait(client)

    def test_another_region_in_the_settings(self, client: TestClient) -> None:
        sync(client)
        client.put("/api/settings", json={"discover": {"interval_hours": 4}})
        assert titles(client)
        client.put("/api/settings", json={"discover": {"region": "BE"}})
        assert titles(client) == []
        assert client.get(f"{DISCOVER}/sources").json()[0]["last_synced_at"] is None

    def test_a_bad_address(self, client: TestClient) -> None:
        response = self.add(client, "channel", channel_id="https://[youtube.com/@naam")
        assert (response.status_code, code(response)) == (404, "channel_not_found")

    def test_following_a_channel(self, client: TestClient, fake: FakeYouTube) -> None:
        response = self.add(client, "channel", channel_id="https://www.youtube.com/@eigenkanaal")
        channel = response.json()
        assert channel["label"] == "Eigen kanaal"
        assert channel["params"] == {"channel_id": OWN_CHANNEL}
        wait(client)
        assert titles(client, source=channel["id"])[0] == "Aflevering 1"
        assert self.add(client, "channel", channel_id=OWN_CHANNEL).json()["id"] == channel["id"]
        for wrong in ("@unknown", "https://example.com/@eigenkanaal", ""):
            response = self.add(client, "channel", channel_id=wrong)
            assert (response.status_code, code(response)) == (404, "channel_not_found")

    def test_the_users_own_channel(self, client: TestClient, fake: FakeYouTube) -> None:
        params = {"channel_id": "@eigenkanaal"}
        body = {"kind": "channel", "params": params, "own": True}
        own = client.post(f"{DISCOVER}/sources", json=body).json()
        assert (own["own"], own["params"]) == (True, {"channel_id": OWN_CHANNEL})
        sync(client)

        newest = ["Aflevering 1", "Aflevering 2", "Aflevering 3"]
        assert titles(client, view="mine")[:3] == newest
        # Own videos are not ideas from others, unless the user asks for them.
        assert "Aflevering 1" not in titles(client)
        assert titles(client, source=own["id"])[0] == "Aflevering 1"

        # A video with clips moves behind the ones without.
        first = client.get(f"{DISCOVER}/feed", params={"view": "mine"}).json()["items"][0]
        choice = client.post(f"{DISCOVER}/videos/{first['video_id']}/source", json={"basis": "own"})
        job = store.create_job(Job(id=new_id(), source_id=choice.json()["id"], status="done"))
        store.replace_clips(job.id, [Clip(id=new_id(), job_id=job.id, start_s=0, end_s=9)])
        page = client.get(f"{DISCOVER}/feed", params={"view": "mine", "limit": 2}).json()
        assert [item["title"] for item in page["items"]] == newest[1:]
        rest = titles(client, view="mine", cursor=page["next_cursor"], limit=50)
        assert rest[-1] == "Aflevering 1"
        assert client.get(f"{DISCOVER}/videos/{first['video_id']}").json()["clip_count"] == 1

        # Changing whose channel it is costs no search and no new list.
        fake.calls.clear()
        other = client.patch(f"{DISCOVER}/sources/{own['id']}", json={"own": False}).json()
        assert other["own"] is False
        assert titles(client, view="mine") == []
        assert "Aflevering 2" in titles(client)
        # Following a channel that is there already can make it the user's own.
        assert client.post(f"{DISCOVER}/sources", json=body).json()["id"] == own["id"]
        assert titles(client, view="mine")[0] == "Aflevering 2"
        assert fake.calls["playlistItems"] == 0

    def test_following_a_channel_without_a_key(self, client: TestClient) -> None:
        config.delete_secret("youtube_api_key")
        response = self.add(client, "channel", channel_id="@eigenkanaal")
        assert (response.status_code, code(response)) == (409, "key_missing")

    def test_too_many_topics(self, client: TestClient) -> None:
        for n in range(10):
            assert self.add(client, "topic", query=f"topic {n}").status_code == 201
        response = self.add(client, "topic", query="one more")
        assert response.status_code == 422
        detail = response.json()["detail"]
        assert (detail["code"], detail["max"], detail["suggested_interval"]) == (
            "too_many_topics",
            10,
            4,
        )
        # Switching one off makes room, and switching it on again checks once more.
        first = client.get(f"{DISCOVER}/sources").json()[1]["id"]
        address = f"{DISCOVER}/sources/{first}"
        assert client.patch(address, json={"enabled": False}).json()["enabled"] is False
        assert self.add(client, "topic", query="one more").status_code == 201
        assert code(client.patch(address, json={"enabled": True})) == "too_many_topics"
        client.put("/api/settings", json={"discover": {"interval_hours": 4}})
        assert client.patch(address, json={"enabled": True}).json()["enabled"] is True

    def test_an_interval_that_does_not_fit_is_not_saved(self, client: TestClient) -> None:
        for n in range(7):
            topic = {"kind": "topic", "params": {"query": f"topic {n}"}}
            assert client.post(f"{DISCOVER}/sources", json=topic).status_code == 201
        response = client.put("/api/settings", json={"discover": {"interval_hours": 2}})
        assert (response.status_code, code(response)) == (422, "too_many_topics")
        assert response.json()["detail"]["max"] == 6
        assert response.json()["detail"]["suggested_interval"] == 3
        settings = client.get("/api/settings").json()
        assert settings["discover"]["interval_hours"] == 3
        # Other settings can still be saved.
        assert client.put("/api/settings", json={"discover": {"region": "BE"}}).status_code == 200

    def test_changing_and_deleting(self, client: TestClient, fake: FakeYouTube) -> None:
        topic = self.add(client, "topic", query="nothing").json()
        wait(client)
        address = f"{DISCOVER}/sources/{topic['id']}"
        assert client.patch(address, json={"label": "Naam"}).json()["label"] == "Naam"
        wait(client)
        assert fake.calls["search"] == 1  # a new name needs no new search
        client.patch(address, json={"params": {"query": "AI"}})
        wait(client)
        assert titles(client, source=topic["id"])
        assert client.delete(address).status_code == 204
        assert client.delete(address).status_code == 404
        assert code(client.patch(address, json={"label": "x"})) == "source_not_found"


class TestStatus:
    def test_without_a_key(self, client: TestClient) -> None:
        config.delete_secret("youtube_api_key")
        status = client.get(f"{DISCOVER}/status").json()
        assert (status["has_key"], status["next_sync_at"]) == (False, None)
        response = client.post(f"{DISCOVER}/sync")
        assert (response.status_code, code(response)) == (409, "key_missing")

    def test_quota(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        sync(client)
        quota = client.get(f"{DISCOVER}/quota").json()
        assert quota["search"] == {"used": 0, "limit": 100, "reserved": 20}
        assert quota["general"] == {"used": 1, "limit": 10_000}
        assert quota["max_topics"] == {"2": 6, "3": 10, "4": 13, "6": 20}
        assert datetime.fromisoformat(quota["resets_at"]) > datetime.now(UTC)
        monkeypatch.setitem(planning.LIMITS, "general", 1)
        response = client.post(f"{DISCOVER}/sync")
        assert (response.status_code, code(response)) == (429, "quota_exceeded")

    def test_the_error_of_the_last_sync(self, client: TestClient, fake: FakeYouTube) -> None:
        fake.interfere = lambda *_: error(403, "accessNotConfigured", "SERVICE_DISABLED")
        assert sync(client)["last_error"] == "api_not_enabled"

    def test_a_sync_that_ends_while_the_status_is_made(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        running = [True]
        read = feed_store.list_sources

        def ends_meanwhile(**options: Any) -> Any:
            running[0] = False
            return read(**options)

        monkeypatch.setattr(type(feed_service), "syncing", property(lambda _: running[0]))
        monkeypatch.setattr(feed_store, "list_sources", ends_meanwhile)
        assert client.get(f"{DISCOVER}/status").json()["syncing"] is True

    def test_a_used_up_quota_is_over_the_next_day(
        self, client: TestClient, fake: FakeYouTube, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake.interfere = lambda *_: error(403, "quotaExceeded")
        status = sync(client)
        resets_at = client.get(f"{DISCOVER}/quota").json()["resets_at"]
        assert status["last_error"] == "quota_exceeded"
        assert datetime.fromisoformat(status["next_sync_at"]) == datetime.fromisoformat(resets_at)
        monkeypatch.setattr(feed_service, "_clock", lambda: datetime.fromisoformat(resets_at))
        assert client.get(f"{DISCOVER}/status").json()["last_error"] is None
        assert client.get(f"{DISCOVER}/sources").json()[0]["last_error"] is None

    @pytest.mark.parametrize(
        ("answer", "expected"),
        [
            (None, "ok"),
            (error(400, "badRequest", "API_KEY_INVALID"), "key_invalid"),
            (error(403, "quotaExceeded"), "quota_exceeded"),
        ],
    )
    def test_testing_the_key(
        self, client: TestClient, fake: FakeYouTube, answer: Any, expected: str
    ) -> None:
        fake.interfere = lambda *_: answer
        assert client.post(f"{DISCOVER}/test-key").json() == {
            "ok": expected == "ok",
            "code": expected,
        }
        assert sum(fake.calls.values()) == 1
        config.delete_secret("youtube_api_key")
        assert client.post(f"{DISCOVER}/test-key").json()["code"] == "key_missing"

    def test_categories_are_asked_once(self, client: TestClient, fake: FakeYouTube) -> None:
        for _ in range(2):
            categories = client.get(f"{DISCOVER}/categories", params={"region": "NL"}).json()
        assert categories[1] == {"id": "10", "title": "Music"}
        assert fake.calls["videoCategories"] == 1
        client.delete(f"{DISCOVER}/data")
        fake.interfere = lambda *_: error(403, "quotaExceeded")
        response = client.get(f"{DISCOVER}/categories")
        assert (response.status_code, code(response)) == (429, "quota_exceeded")

    def test_countries_need_a_key_and_are_asked_once(
        self, client: TestClient, fake: FakeYouTube
    ) -> None:
        client.delete(f"{DISCOVER}/data")  # also what an earlier test left in memory
        config.delete_secret("youtube_api_key")
        response = client.get(f"{DISCOVER}/regions")
        assert (response.status_code, code(response)) == (409, "key_missing")

        config.set_secret("youtube_api_key", "AIza-test-key-0123456789")
        for _ in range(2):
            assert client.get(f"{DISCOVER}/regions").json() == list(REGIONS)
        assert fake.calls["i18nRegions"] == 1

    def test_deleting_all_data(self, client: TestClient) -> None:
        sync(client)
        assert client.delete(f"{DISCOVER}/data").status_code == 204
        assert client.get(f"{DISCOVER}/feed").json()["total"] == 0
        assert client.get(f"{DISCOVER}/status").json()["last_synced_at"] is None


class TestPlayer:
    def test_the_page_around_the_player(self, client: TestClient) -> None:
        sync(client)
        identifier = video_id("talk")
        embed = client.get(f"{DISCOVER}/videos/{identifier}").json()["embed_url"]
        # An iframe cannot send the token.
        page = client.get(embed, headers={"X-TrendKnip-Token": ""})
        assert page.status_code == 200
        source = re.search(r'<iframe src="([^"]+)"', page.text)
        assert source
        assert source[1].startswith(f"https://www.youtube-nocookie.com/embed/{identifier}?")
        assert "autoplay" not in page.text
        assert "<script" not in page.text

        assert page.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        policy = page.headers["Content-Security-Policy"]
        assert "default-src 'none'" in policy
        assert "frame-src https://www.youtube-nocookie.com;" in policy
        assert "frame-ancestors http://tauri.localhost tauri://localhost" in policy
        assert "unsafe" not in policy

    def test_needs_a_signature_and_a_real_id(self, client: TestClient) -> None:
        assert client.get(f"/media/embed/{video_id('talk')}").status_code == 403
        security = client.app.state.security  # type: ignore[attr-defined]
        for wrong in ('"><script>', "short", "a" * 12):
            assert client.get(security.sign(f"/media/embed/{wrong}")).status_code in (404, 422)

    def test_an_unknown_video(self, client: TestClient) -> None:
        response = client.get(f"{DISCOVER}/videos/{video_id('nothing')}")
        assert (response.status_code, code(response)) == (404, "video_not_found")


def test_expired_data_is_gone_when_the_app_starts(
    fake: FakeYouTube, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as client:
        sync(client)
    later = datetime.now(UTC) + timedelta(days=31)
    monkeypatch.setattr(planning, "now_utc", lambda: later)
    with make_client():
        assert feed_store.get_item(video_id("talk"), datetime.now(UTC)) is None


def test_the_feed_updates_by_itself(fake: FakeYouTube) -> None:
    """With the real scheduler, as in the app."""
    with make_client() as client:
        for _ in range(200):
            if titles(client):
                return
    raise AssertionError("the feed stayed empty")
