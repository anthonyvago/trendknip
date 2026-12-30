"""The publish routes (docs/API.md, "Publish")."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fake_postiz import FakePostiz
from fastapi.testclient import TestClient
from helpers import make_client
from publish_fixtures import LINKEDIN, YOUTUBE, add_export, later, make_clip, request, rights

from trendknip import app as app_module
from trendknip import config, paths
from trendknip.db import publish_store, rights_store, store
from trendknip.db.models import Transcript as TranscriptRow
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.publish.sender import sender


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
    monkeypatch.setattr(rights_store, "get_rights", lambda _: rights("creative_commons", by))
    clip = make_clip(title="Vertrouwen", hook="Kijk hier", start_word=1, end_word=2)
    file = paths.job_work_dir(clip.job_id) / "transcript.json"
    words = [Word(text, i, i + 1) for i, text in enumerate(["Buiten", "Klanten", "klanten"])]
    Transcript(words=words, language="nl").save(Path(file))
    store.upsert_transcript(TranscriptRow(job_id=clip.job_id, json_path=str(file), language="nl"))

    payload = {"clip_id": clip.id, "provider": "youtube"}
    found = client.post("/api/publish/suggest", json=payload).json()

    assert found == {
        "title": "Vertrouwen",
        "content": f"Kijk hier\n\n{by}",
        "hashtags": ["#vertrouwen", "#klanten"],
        "attribution": by,
    }
    payload["provider"] = "threads"
    assert client.post("/api/publish/suggest", json=payload).status_code == 422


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
    assert "own_contribution" not in found
    assert "media_path" not in found


def test_posting_now_needs_a_confirmation(client: TestClient, fake_postiz: FakePostiz) -> None:
    payload = request(make_clip(), mode="now", confirmed=False)

    response = client.post("/api/publish", json=payload)

    assert (response.status_code, code(response)) == (409, "not_confirmed")
    assert fake_postiz.posts == []


def test_problems_come_with_the_refusal(client: TestClient) -> None:
    response = client.post("/api/publish", json=request(make_clip(exported=False)))

    assert (response.status_code, code(response)) == (422, "validation_failed")
    assert response.json()["detail"]["problems"][0]["code"] == "not_exported"


def test_retry_and_confirm(client: TestClient, fake_postiz: FakePostiz) -> None:
    fake_postiz.cut("POST /posts", "received")
    [created] = client.post("/api/publish", json=request(make_clip())).json()
    sender.wait()
    url = f"/api/publish/{created['id']}/retry"

    response = client.post(url)
    assert (response.status_code, code(response)) == (409, "unknown_outcome")

    assert client.post(url, json={"confirmed": True}).status_code == 200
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
