"""The rights choice and the checks before an analysis, through the API."""

from __future__ import annotations

import asyncio
import functools
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client
from media_files import make_video

from trendknip import app as app_module
from trendknip import disk, paths, rights
from trendknip.api import rights as rights_api
from trendknip.db import connection, rights_store, store
from trendknip.db.models import Clip, Job, Source, new_id
from trendknip.importers import ImportRequest
from trendknip.pipeline.transcript import Transcript, Word

VIDEO = "abc-DEF_123"


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def choose(client: TestClient, basis: str = "own", video_id: str = VIDEO, **extra: str):
    return client.post(f"/api/discover/videos/{video_id}/source", json={"basis": basis, **extra})


def code(response) -> str:
    return response.json()["detail"]["code"]


class TestChoice:
    def test_creates_a_pending_source_with_rights(self, client: TestClient) -> None:
        add_feed_video(VIDEO)

        source = choose(client, "permission", note="Mail of 12 May").json()

        assert source["type"] == "youtube"
        assert source["file_state"] == "pending"
        assert source["url"] == f"https://www.youtube.com/watch?v={VIDEO}"
        assert source["rights"]["basis"] == "permission"
        assert source["rights"]["note"] == "Mail of 12 May"
        assert source["rights"]["confirmed_at"]

    def test_the_same_video_keeps_one_source(self, client: TestClient) -> None:
        add_feed_video(VIDEO)

        first = choose(client, "own").json()
        second = choose(client, "permission", note="Mail").json()

        assert first["id"] == second["id"]
        assert second["rights"]["basis"] == "permission"

    def test_a_choice_without_an_analysis_is_not_a_project(self, client: TestClient) -> None:
        add_feed_video(VIDEO)
        source = choose(client, "own").json()

        assert client.get("/api/sources").json() == []
        assert client.get(f"/api/sources/{source['id']}").status_code == 200

        store.create_job(Job(id=new_id(), source_id=source["id"], status="failed"))
        assert [item["id"] for item in client.get("/api/sources").json()] == [source["id"]]

    def test_what_the_user_adds(self, client: TestClient) -> None:
        add_feed_video(VIDEO)
        answer = {"basis": "permission", "note": "Mail", "contribution": ["voice", "intro"]}
        source = client.post(f"/api/discover/videos/{VIDEO}/source", json=answer).json()
        assert source["rights"]["contribution"] == ["voice", "intro"]

        url = f"/api/sources/{source['id']}/rights"
        credit = client.put(url, json={"basis": "permission", "attribution": "Jip"}).json()
        assert credit["rights"]["contribution"] == ["voice", "intro"]
        nothing = client.put(url, json={"basis": "permission", "contribution": []}).json()
        assert nothing["rights"]["contribution"] == []
        assert client.put(url, json={"basis": "own"}).json()["rights"]["contribution"] is None
        wrong = {"basis": "permission", "contribution": ["fame"]}
        assert client.put(url, json=wrong).status_code == 422

    def test_unknown_video(self, client: TestClient) -> None:
        response = choose(client)

        assert response.status_code == 404
        assert code(response) == "video_not_found"

    def test_permission_needs_a_note(self, client: TestClient) -> None:
        add_feed_video(VIDEO)

        response = choose(client, "permission", note="  ")

        assert response.status_code == 422
        assert code(response) == "note_required"
        assert store.list_sources() == []

    def test_choosing_the_same_again_keeps_the_agreed_texts(self, client: TestClient) -> None:
        add_feed_video(VIDEO)
        source_id = choose(client, "permission", note="Mail").json()["id"]
        client.put(
            f"/api/sources/{source_id}/rights",
            json={"basis": "permission", "attribution": "Video by Maker"},
        )

        same = choose(client, "permission").json()["rights"]
        other = choose(client, "own").json()["rights"]

        assert (same["note"], same["attribution"]) == ("Mail", "Video by Maker")
        assert (other["note"], other["attribution"]) == ("", "")

    def test_creative_commons_only_when_the_api_says_so(self, client: TestClient) -> None:
        add_feed_video(VIDEO, license="youtube")

        response = choose(client, "creative_commons")

        assert response.status_code == 422
        assert code(response) == "license_not_cc"

    def test_creative_commons_fills_in_the_attribution(self, client: TestClient) -> None:
        add_feed_video(VIDEO, license="creativeCommon", title="A\n talk", channel_title="Maker")
        source_id = choose(client, "creative_commons").json()["id"]

        source = client.put(
            f"/api/sources/{source_id}/rights",
            json={"basis": "creative_commons", "attribution": "somebody else"},
        ).json()

        url = f"https://www.youtube.com/watch?v={VIDEO}"
        assert source["rights"]["attribution"] == f'"A talk" | Maker | {url} | CC BY'

    def test_the_credit_has_no_characters_that_youtube_refuses(self, client: TestClient) -> None:
        add_feed_video(VIDEO, license="creativeCommon", title="1 < 2 > 0", channel_title="<Maker>")

        source = choose(client, "creative_commons").json()

        url = f"https://www.youtube.com/watch?v={VIDEO}"
        assert source["rights"]["attribution"] == f'"1 2 0" | Maker | {url} | CC BY'
        own_words = {"basis": "permission", "note": "Mail", "attribution": " Video by\n<Maker> "}
        changed = client.put(f"/api/sources/{source['id']}/rights", json=own_words).json()
        assert changed["rights"]["attribution"] == "Video by Maker"

    def test_creative_commons_stays_valid_after_the_feed_forgot(self, client: TestClient) -> None:
        add_feed_video(VIDEO, license="creativeCommon")
        source = choose(client, "creative_commons").json()
        with connection() as conn:
            conn.execute("DELETE FROM feed_videos")

        response = client.put(
            f"/api/sources/{source['id']}/rights", json={"basis": "creative_commons"}
        )

        assert response.status_code == 200
        assert response.json()["rights"]["attribution"] == source["rights"]["attribution"]

    def test_a_local_file_cannot_be_creative_commons(self, client: TestClient) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))

        response = client.put(
            f"/api/sources/{source.id}/rights", json={"basis": "creative_commons"}
        )

        assert code(response) == "license_not_cc"

    def test_unknown_basis_is_refused(self, client: TestClient) -> None:
        add_feed_video(VIDEO)

        assert choose(client, "fair_use").status_code == 422


class TestStart:
    def start(self, client: TestClient, source_id: str, **extra: bool):
        return client.post("/api/jobs", json={"source_id": source_id, **extra})

    def test_a_local_file_needs_a_choice_too(self, client: TestClient) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))

        refused = self.start(client, source.id)
        client.put(f"/api/sources/{source.id}/rights", json={"basis": "own"})

        assert refused.status_code == 409
        assert code(refused) == "rights_required"
        assert self.start(client, source.id).status_code == 201

    def test_module_is_off_by_default(self, client: TestClient) -> None:
        add_feed_video(VIDEO)
        source_id = choose(client).json()["id"]

        response = self.start(client, source_id)

        assert response.status_code == 409
        assert code(response) == "file_required"

    def test_module_needs_the_explanation_to_be_accepted(self, client: TestClient) -> None:
        client.put("/api/settings", json={"imports": {"youtube_enabled": True}})

        assert not rights.youtube_import_enabled()

    def test_enabled_module_starts_a_job(self, client: TestClient) -> None:
        enable_youtube_import()
        add_feed_video(VIDEO)

        assert self.start(client, choose(client).json()["id"]).status_code == 201

    def test_a_withdrawn_licence_stops_the_download(self, client: TestClient) -> None:
        enable_youtube_import()
        add_feed_video(VIDEO, license="creativeCommon")
        source_id = choose(client, "creative_commons").json()["id"]
        with connection() as conn:
            conn.execute("UPDATE feed_videos SET license = 'youtube'")

        refused = self.start(client, source_id)

        assert (refused.status_code, code(refused)) == (422, "license_not_cc")
        # Another right is a new choice.
        choose(client, "permission", note="Mail")
        assert self.start(client, source_id).status_code == 201

    def test_with_the_file_there_a_changed_licence_keeps_the_choice(
        self, client: TestClient
    ) -> None:
        add_feed_video(VIDEO, license="creativeCommon")
        source = choose(client, "creative_commons").json()
        stored = store.get_source(source["id"])
        store.update_source(replace(stored, file_state="present"))
        with connection() as conn:
            conn.execute("UPDATE feed_videos SET license = 'youtube'")

        again = client.put(
            f"/api/sources/{source['id']}/rights", json={"basis": "creative_commons"}
        )

        assert again.status_code == 200
        assert again.json()["rights"]["attribution"] == source["rights"]["attribution"]

    def test_the_licence_counts_when_the_feed_forgot_the_video(self, client: TestClient) -> None:
        enable_youtube_import()
        add_feed_video(VIDEO, license="creativeCommon")
        source_id = choose(client, "creative_commons").json()["id"]
        with connection() as conn:
            conn.execute("DELETE FROM feed_videos")

        assert self.start(client, source_id).status_code == 201

    @pytest.mark.parametrize("duration_s", [3 * 3600 + 1, 10_500])
    def test_large_video_needs_confirmation_once(
        self, client: TestClient, duration_s: int, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            disk.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 10**12})()
        )
        enable_youtube_import()
        add_feed_video(VIDEO, duration_s=duration_s)
        source_id = choose(client).json()["id"]

        refused = self.start(client, source_id)

        assert refused.status_code == 409
        assert code(refused) == "confirm_large"
        assert refused.json()["detail"]["estimated_bytes"] > 5e9
        assert self.start(client, source_id, confirm_large=True).status_code == 201
        assert self.start(client, source_id).status_code == 201

    def test_full_disk(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        enable_youtube_import()
        add_feed_video(VIDEO, duration_s=600)
        monkeypatch.setattr(
            disk.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 1000})()
        )

        response = self.start(client, choose(client).json()["id"])

        assert response.status_code == 507
        assert code(response) == "disk_full"
        detail = response.json()["detail"]
        assert detail["needed_bytes"] == 2 * detail["estimated_bytes"] + disk.RESERVE_BYTES
        assert detail["free_bytes"] == 1000

    def test_estimate_before_and_after_the_choice(self, client: TestClient) -> None:
        add_feed_video(VIDEO, duration_s=600)

        before = client.get(f"/api/discover/videos/{VIDEO}/import-estimate").json()
        source_id = choose(client).json()["id"]
        after = client.get(f"/api/sources/{source_id}/import-estimate").json()

        assert before["duration_s"] == after["duration_s"] == 600
        assert before["estimated_bytes"] == after["estimated_bytes"] == 300_000_000
        assert before["needs_confirmation"] is False
        assert before["free_bytes"] > 0

    def test_estimate_of_an_unknown_video(self, client: TestClient) -> None:
        response = client.get("/api/discover/videos/unknown/import-estimate")

        assert code(response) == "video_not_found"


class TestChooseFile:
    def test_attaches_a_file_and_keeps_the_rest(self, client: TestClient, tmp_path: Path) -> None:
        add_feed_video(VIDEO)
        before = choose(client, "permission", note="Mail").json()

        after = client.post(
            f"/api/sources/{before['id']}/file",
            json={"path": str(make_video(tmp_path / "a.mp4", duration_s=2))},
        ).json()

        assert after["file_state"] == "present"
        for key in ("id", "title", "url", "video_id", "channel", "rights"):
            assert after[key] == before[key]
        assert client.post("/api/jobs", json={"source_id": before["id"]}).status_code == 201
        assert code(client.post(f"/api/sources/{before['id']}/file", json={"path": "/x.mp4"})) == (
            "file_present"
        )

    def test_the_sound_is_there_before_the_project_opens(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        source = store.create_source(
            Source(id=new_id(), type="upload", path="", duration_s=4, file_state="removed")
        )
        job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
        store.replace_clips(job.id, [Clip(id=new_id(), job_id=job.id, start_s=0, end_s=4)])
        folder = paths.job_work_dir(job.id)
        Transcript(words=[Word("a", 0, 1), Word("b", 3, 4)]).save(folder / "transcript.json")
        rights_store.save(source.id, rights_store.Rights("own"))

        video = make_video(tmp_path / "a.mp4", duration_s=4)
        answer = client.post(f"/api/sources/{source.id}/file", json={"path": str(video)})

        assert answer.status_code == 200, answer.text
        deadline = time.monotonic() + 10
        # Nobody asked for the pauses.
        while not (folder / "pauses.json").exists():
            assert time.monotonic() < deadline
            time.sleep(0.05)
        assert (folder / "audio.wav").exists()

    def test_refuses_what_is_not_a_video(self, client: TestClient, tmp_path: Path) -> None:
        add_feed_video(VIDEO)
        source_id = choose(client).json()["id"]
        text = tmp_path / "notes.txt"
        text.write_text("hello")
        fake = tmp_path / "fake.mp4"
        fake.write_text("hello")

        def attach(path: Path):
            return client.post(f"/api/sources/{source_id}/file", json={"path": str(path)})

        assert attach(text).status_code == 415
        assert code(attach(fake)) == "unreadable_media"
        assert client.get(f"/api/sources/{source_id}").json()["file_state"] == "pending"

    def test_not_while_a_job_uses_the_source(self, client: TestClient, tmp_path: Path) -> None:
        add_feed_video(VIDEO)
        source_id = choose(client).json()["id"]
        store.create_job(Job(id=new_id(), source_id=source_id))

        response = client.post(f"/api/sources/{source_id}/file", json={"path": "/a.mp4"})

        assert code(response) == "busy"

    def test_existing_clips_need_the_same_video(self, client: TestClient, tmp_path: Path) -> None:
        source = store.create_source(
            Source(id=new_id(), type="upload", path="", duration_s=600, file_state="removed")
        )
        job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
        store.replace_clips(job.id, [Clip(id=new_id(), job_id=job.id, start_s=500, end_s=530)])

        response = client.post(
            f"/api/sources/{source.id}/file",
            json={"path": str(make_video(tmp_path / "a.mp4", duration_s=2))},
        )

        assert response.status_code == 422
        assert code(response) == "file_mismatch"
        assert not list(paths.source_media_dir(source.id).iterdir())
        assert client.get(f"/api/sources/{source.id}").json()["file_state"] == "removed"

    def test_no_job_while_the_file_is_copied(
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        enable_youtube_import()
        add_feed_video(VIDEO)
        source_id = choose(client).json()["id"]
        job = store.create_job(Job(id=new_id(), source_id=source_id, status="failed"))
        during = []

        async def slow_copy(request: ImportRequest, _progress: object) -> Source:
            post = functools.partial(asyncio.to_thread, client.post)
            create = await post("/api/jobs", json={"source_id": source_id})
            retry = await post(f"/api/jobs/{job.id}/retry")
            during.extend([code(create), code(retry)])
            return store.update_source(replace(request.source, file_state="present"))

        monkeypatch.setattr(rights_api, "run_import", slow_copy)
        response = client.post(f"/api/sources/{source_id}/file", json={"path": "/a.mp4"})

        assert response.status_code == 200
        assert during == ["busy", "busy"]
        assert client.post(f"/api/jobs/{job.id}/retry").status_code == 200


def test_deleting_a_source_deletes_its_rights(initialised_db: int) -> None:
    source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))
    rights.choose(source, "own")

    with connection() as conn:
        conn.execute("DELETE FROM sources WHERE id = ?", (source.id,))

    assert rights_store.get(source.id) is None
