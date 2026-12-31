"""The publish routes (docs/API.md, "Publish")."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest
from fake_postiz import FakePostiz
from fastapi.testclient import TestClient
from helpers import make_client
from publish_fixtures import LINKEDIN, YOUTUBE, add_export, later, make_clip, request, rights

from trendknip import app as app_module
from trendknip import config, db
from trendknip.db import publish_store, rights_store, store
from trendknip.publish import client as postiz_client
from trendknip.publish.sender import sender
from trendknip.security import Security


@pytest.fixture
def client(fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client
        sender.wait()


def code(response) -> str:
    return response.json()["detail"]["code"]


def test_needs_the_session_token(fake_postiz: FakePostiz) -> None:
    with make_client(authenticated=False) as anonymous:
        assert anonymous.get("/api/publish/channels").status_code in (401, 403)
        assert anonymous.post("/api/publish", json={}).status_code in (401, 403)


def test_connection_test(client: TestClient, fake_postiz: FakePostiz) -> None:
    assert client.post("/api/publish/test").json() == {"ok": True, "code": "ok"}

    fake_postiz.key = "another"
    assert client.post("/api/publish/test").json() == {"ok": False, "code": "key_invalid"}


def test_channels(client: TestClient, fake_postiz: FakePostiz) -> None:
    fake_postiz.channels[1]["picture"] = "javascript:alert(1)"
    channels = {c["provider"]: c for c in client.get("/api/publish/channels").json()}

    assert channels["youtube"] == {
        "id": "ch-youtube",
        "name": "Mijn kanaal",
        "provider": "youtube",
        "picture": None,
        "disabled": False,
        "refresh_needed": False,
        "supported": True,
        "text_limit": 5000,
        "title_limit": 100,
    }
    assert channels["instagram"]["picture"] is None
    assert channels["facebook"]["refresh_needed"] is True
    assert channels["threads"]["supported"] is False


def test_channels_without_a_key(client: TestClient) -> None:
    config.delete_secret("postiz_api_key")
    response = client.get("/api/publish/channels")

    assert (response.status_code, code(response)) == (409, "key_missing")


def test_suggest(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    by = "Bron: Kanaal, CC BY"
    monkeypatch.setattr(rights_store, "get", lambda _: rights("creative_commons", by))
    clip = make_clip(
        title="Vertrouwen",
        description="Kijk hier",
        hashtags=["klanten"],
    )
    payload = {"clip_id": clip.id, "provider": "youtube"}

    assert client.post("/api/publish/suggest", json=payload).json() == {
        "title": "Vertrouwen",
        "content": f"Kijk hier\n\n{by}",
        "hashtags": ["#klanten"],
        "attribution": by,
    }
    payload["provider"] = "threads"
    assert client.post("/api/publish/suggest", json=payload).status_code == 422


@pytest.mark.parametrize(
    ("provider", "title"), [("youtube", "Dit is mijn eigen stuk"), ("tiktok", "")]
)
def test_suggest_for_a_clip_the_user_marked(client: TestClient, provider: str, title: str) -> None:
    """It has only a title: no score, no hook, and no suggested texts."""
    clip = make_clip(title="Dit is mijn eigen stuk", provider="own")

    found = client.post("/api/publish/suggest", json={"clip_id": clip.id, "provider": provider})

    assert found.json() == {
        "title": title,
        "content": "Dit is mijn eigen stuk",
        "hashtags": [],
        "attribution": "",
    }


def test_validate_reports_the_limit(client: TestClient) -> None:
    channel = {**LINKEDIN, "content": "x" * 3001}
    answer = client.post("/api/publish/validate", json=request(make_clip(), channel)).json()

    assert answer == {
        "problems": [{"index": 0, "field": "content", "code": "text_too_long", "limit": 3000}]
    }


def test_publish_and_follow(client: TestClient, fake_postiz: FakePostiz) -> None:
    clip = make_clip()
    response = client.post("/api/publish", json=request(clip, YOUTUBE, mode="schedule"))
    assert response.status_code == 202
    [created] = response.json()
    assert created["status"] == "pending"
    assert created["export_id"] == store.list_exports(clip.id)[0].id
    sender.wait()

    found = client.get(f"/api/publish/{created['id']}").json()

    assert found["status"] == "scheduled"
    assert (found["progress"], found["error_code"], found["retry_at"]) == (None, None, None)
    assert (found["settings"], found["own_contribution"]) == (YOUTUBE["settings"], "")
    assert "media_path" not in found


def test_posting_now_needs_a_confirmation(client: TestClient, fake_postiz: FakePostiz) -> None:
    payload = request(make_clip(), mode="now", confirmed=False)

    response = client.post("/api/publish", json=payload)

    assert (response.status_code, code(response)) == (409, "not_confirmed")
    assert fake_postiz.posts == []


def test_problems_come_with_the_refusal(client: TestClient) -> None:
    response = client.post(
        "/api/publish", json=request(make_clip(exported=False, source_kept=False))
    )

    assert (response.status_code, code(response)) == (422, "validation_failed")
    assert response.json()["detail"]["problems"][0]["code"] == "not_exported"


def test_retry_and_confirm(client: TestClient, fake_postiz: FakePostiz) -> None:
    fake_postiz.cut("POST /posts", "received")
    [created] = client.post("/api/publish", json=request(make_clip())).json()
    sender.wait()
    url = f"/api/publish/{created['id']}/retry"

    response = client.post(url)
    assert (response.status_code, code(response)) == (409, "unknown_outcome")

    assert client.post(url, json={"accept": ["unknown_outcome"]}).status_code == 200
    sender.wait()
    assert len(fake_postiz.posts) == 1


def test_delete(client: TestClient, fake_postiz: FakePostiz) -> None:
    [created] = client.post("/api/publish", json=request(make_clip())).json()
    sender.wait()

    assert client.delete(f"/api/publish/{created['id']}").status_code == 204
    assert fake_postiz.posts == []
    assert client.get(f"/api/publish/{created['id']}").status_code == 404


def test_calendar_range(client: TestClient) -> None:
    clip = make_clip()
    at = later(days=5)
    for text, moment in (("a", at), ("b", later(days=6))):
        channel = {**LINKEDIN, "content": text}
        payload = request(clip, channel, mode="schedule", scheduled_at=moment)
        assert client.post("/api/publish", json=payload).status_code == 202
        sender.wait()

    def texts(start: str, end: str) -> list[str]:
        params = {"from": start.replace("+00:00", "Z"), "to": end, "refresh": "true"}
        found = client.get("/api/publish/calendar", params=params)
        return [p["content"] for p in found.json()]

    assert texts(at, later(days=5, hours=12)) == ["a"]
    assert texts(later(days=4), at) == []
    assert texts(at, later(days=7)) == ["a", "b"]
    assert client.get("/api/publish/calendar").status_code == 200


def test_a_restart_stops_what_was_being_sent(client: TestClient, fake_postiz: FakePostiz) -> None:
    [created] = client.post("/api/publish", json=request(make_clip())).json()
    sender.wait()
    publish_store.update(created["id"], status="uploaded", remote_post_id=None)

    with make_client() as restarted:
        found = restarted.get(f"/api/publish/{created['id']}").json()

    assert (found["status"], found["error_code"]) == ("failed", "unknown_outcome")


def test_progress_during_the_upload(client: TestClient, fake_postiz: FakePostiz) -> None:
    clip = make_clip(exported=False)
    add_export(clip.id, size=2_000_000)
    seen: list[float | None] = []

    def look() -> None:
        [publication] = publish_store.list_all()
        seen.append(sender.progress(publication.id))

    fake_postiz.do("POST /upload", "received", look)
    client.post("/api/publish", json=request(clip))
    sender.wait()

    assert seen == [1]


def test_retry_names_the_publication_in_the_way(
    client: TestClient, fake_postiz: FakePostiz
) -> None:
    clip = make_clip()
    fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
    [failed] = client.post("/api/publish", json=request(clip)).json()
    sender.wait()
    [again] = client.post("/api/publish", json=request(clip)).json()
    sender.wait()

    response = client.post(f"/api/publish/{failed['id']}/retry", json={"accept": ["duplicate"]})

    assert (response.status_code, code(response)) == (409, "duplicate")
    assert response.json()["detail"]["publication_id"] == again["id"]


def test_retry_reports_problems(client: TestClient, fake_postiz: FakePostiz) -> None:
    clip = make_clip()
    fake_postiz.answer("POST /posts", 400, {"message": "x"}, phase="received")
    [failed] = client.post("/api/publish", json=request(clip)).json()
    sender.wait()
    store.update_clip(clip.id, status="discarded")

    response = client.post(f"/api/publish/{failed['id']}/retry")

    assert (response.status_code, code(response)) == (422, "validation_failed")
    assert response.json()["detail"]["problems"][0]["code"] == "clip_not_approved"


def test_deleting_what_is_online(client: TestClient, fake_postiz: FakePostiz) -> None:
    [created] = client.post("/api/publish", json=request(make_clip(), mode="now")).json()
    sender.wait()
    fake_postiz.posts[0] |= {"state": "PUBLISHED", "releaseURL": "https://youtu.be/x"}
    url = f"/api/publish/{created['id']}"

    response = client.delete(url)

    assert (response.status_code, code(response)) == (409, "already_published")
    found = response.json()["detail"]["publication"]
    assert (found["status"], found["remote_url"]) == ("published", "https://youtu.be/x")
    assert client.delete(url, params={"local_only": True}).status_code == 204
    assert len(fake_postiz.posts) == 1


@pytest.mark.parametrize(
    ("field", "text"),
    [("content", "a\ud800b"), ("content", "a\x00b"), ("title", "a\x1bb"), ("clip_id", "\ud800")],
)
def test_unusable_text_is_refused_neatly(client: TestClient, field: str, text: str) -> None:
    payload = request(make_clip(), {**LINKEDIN, field: text})

    # json.dumps writes the lone surrogate as an escape, like a browser does.
    response = client.post(
        "/api/publish/validate",
        content=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, code(response)) == (422, "invalid_request")
    assert response.json()["detail"]["fields"] == [f"items.0.{field}"]


def test_dates_out_of_range(client: TestClient) -> None:
    params = {"from": "0001-01-01T00:00:00+05:00"}

    assert client.get("/api/publish/calendar", params=params).status_code == 422


def test_a_slow_postiz_does_not_stop_the_app(
    client: TestClient, fake_postiz: FakePostiz, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(postiz_client, "_DEADLINE_S", 5)
    [created] = client.post("/api/publish", json=request(make_clip(), mode="schedule")).json()
    sender.wait()
    stop = fake_postiz.trickle("GET /integrations")

    def refresh(_: int) -> str:
        return code(client.get("/api/publish/calendar", params={"refresh": True}))

    with ThreadPoolExecutor(12) as pool:
        started = time.monotonic()
        answers = pool.map(refresh, range(12))
        time.sleep(0.3)

        # Meanwhile everything local answers at once.
        assert client.get("/api/settings").status_code == 200
        assert client.get("/api/publish/calendar").status_code == 200
        url = f"/api/publish/{created['id']}"
        assert client.delete(url, params={"local_only": True}).status_code == 204
        assert time.monotonic() - started < 4

        assert set(answers) == {"unreachable"}
    # One call for all of them, stopped at the deadline.
    assert time.monotonic() - started < 9
    assert fake_postiz.count("GET /integrations") == 2
    stop.set()


def test_what_was_being_sent_is_stopped_when_the_real_server_starts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server starts the job queue itself, later. Publishing does not wait for it."""
    monkeypatch.setattr(app_module.feed_service, "start", lambda: None)
    db.init()
    clip = make_clip()
    waiting = publish_store.Publication(
        id="waiting",
        batch_id="batch",
        clip_id=clip.id,
        clip_title=clip.title,
        export_id="",
        integration_id="ch-linkedin",
        channel_name="Mijn bedrijf",
        provider="linkedin-page",
        mode="now",
        content="Tekst",
    )
    publish_store.create([waiting])

    with TestClient(app_module.create_app(Security("x" * 16), start_jobs=False)):
        stopped = publish_store.get("waiting")

    assert stopped is not None
    assert (stopped.status, stopped.error_code) == ("failed", "interrupted")


class TestExportedVideo:
    def test_plays_the_file_that_is_published(self, client: TestClient) -> None:
        export = store.list_exports(make_clip().id)[0]

        url = client.get(f"/api/exports/{export.id}/media").json()["video_url"]

        assert client.get(url).content == Path(export.path).read_bytes()
        assert client.get(f"/media/export/{export.id}").status_code == 403

    @pytest.mark.parametrize("problem", ["outside", "link", "replaced", "gone"])
    def test_never_another_file(self, client: TestClient, tmp_path: Path, problem: str) -> None:
        clip = make_clip()
        export = store.list_exports(clip.id)[0]
        file = Path(export.path)
        private = tmp_path / "private.mp4"
        private.write_bytes(file.read_bytes())
        if problem == "outside":
            export = store.create_export(replace(export, id="outside", path=str(private)))
        elif problem == "replaced":
            file.write_bytes(b"something else")
        else:
            file.unlink()
            if problem == "link":
                file.symlink_to(private)

        signed = client.app.state.security.sign(f"/media/export/{export.id}")  # type: ignore[attr-defined]

        assert code(client.get(f"/api/exports/{export.id}/media")) == "media_missing"
        assert client.get(signed).status_code == 404

    def test_a_folder_the_user_chose(self, client: TestClient, tmp_path: Path) -> None:
        export = store.list_exports(make_clip().id)[0]
        chosen = tmp_path / "Mijn clips"
        chosen.mkdir()
        moved = Path(export.path).rename(chosen / "clip.mp4")
        export = store.create_export(replace(export, id="chosen", path=str(moved)))
        client.put("/api/settings", json={"export": {"directory": str(chosen)}})

        assert client.get(f"/api/exports/{export.id}/media").status_code == 200
