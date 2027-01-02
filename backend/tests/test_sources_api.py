"""Importing, attaching subtitles, playing, and removing sources through the API."""

from __future__ import annotations

import shutil
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import make_audio, make_video, pitch_of, run_ffmpeg, samples_of, two_tracks

from trendknip import app as app_module
from trendknip import disk, paths
from trendknip.db import publish_store, store
from trendknip.db.models import Clip, Export, Job, Source, new_id
from trendknip.db.publish_store import Publication
from trendknip.importers import IMPORTERS, ImportRequest, adding, files, run_import
from trendknip.importers.base import ProgressFn
from trendknip.jobs import previews
from trendknip.pipeline import ffmpeg
from trendknip.security import TOKEN_HEADER

pytestmark = pytest.mark.slow

SRT = "1\n00:00:00,500 --> 00:00:02,000\nHallo daar.\n"


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("media")
    return make_video(folder / "Mijn video.mp4", size="640x360", duration_s=3)


def import_path(client: TestClient, path: Path | str):
    return client.post("/api/sources/import", json={"path": str(path)})


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def media_files_left() -> list[Path]:
    return [p for p in paths.media_dir().rglob("*") if p.is_file()]


class TestImport:
    def test_copies_the_file(self, client: TestClient, video: Path) -> None:
        response = import_path(client, video)

        assert response.status_code == 201
        body = response.json()
        assert body["title"] == "Mijn video"
        assert body["filename"] == "Mijn video.mp4"
        assert (body["width"], body["height"]) == (640, 360)
        assert body["file_state"] == "present"
        assert body["size_bytes"] == video.stat().st_size
        assert video.exists()
        assert client.get("/api/sources").json() == [body]
        assert client.get(f"/api/sources/{body['id']}").json() == body

    def test_the_same_file_again_asks_first(self, client: TestClient, video: Path) -> None:
        first = import_path(client, video).json()
        refused = import_path(client, video)
        assert (refused.status_code, error_code(refused)) == (409, "already_added")
        assert refused.json()["detail"]["source_id"] == first["id"]
        assert refused.json()["detail"]["job_id"] is None
        upload = {"file": (video.name, video.read_bytes())}
        assert error_code(client.post("/api/sources/upload", files=upload)) == "already_added"
        assert len(client.get("/api/sources").json()) == 1

        again = {"path": str(video), "again": True}
        assert client.post("/api/sources/import", json=again).status_code == 201
        assert client.post("/api/sources/upload?again=true", files=upload).status_code == 201
        assert len(client.get("/api/sources").json()) == 3

    def test_another_file_with_the_same_name(
        self, client: TestClient, video: Path, tmp_path: Path
    ) -> None:
        import_path(client, video)
        other = make_video(tmp_path / video.name, size="640x360", duration_s=2)
        assert import_path(client, other).status_code == 201

    def test_tells_how_far_the_copy_is(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[float | None] = []
        check_media = files.check_media

        def check(file: Path) -> ffmpeg.MediaInfo:
            seen.append(adding.progress_of("mine"))
            return check_media(file)

        def ask() -> float | None:
            return client.get("/api/sources/importing/mine").json()["progress"]

        monkeypatch.setattr(files, "_clone", lambda *_: False)
        monkeypatch.setattr(files, "check_media", check)
        assert ask() is None
        body = {"path": str(video), "import_id": "mine"}
        assert client.post("/api/sources/import", json=body).status_code == 201
        assert seen == [1.0]
        assert ask() is None

    def test_a_copy_counts_as_work_and_stops_at_once(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        reached, go_on = threading.Event(), threading.Event()
        steps: list[int] = []

        def slow(original: Path, target: Path, progress: ProgressFn) -> None:
            for step in range(100):
                target.write_bytes(b"x" * step)
                progress(step / 100)
                steps.append(step)
                if step == 2:
                    reached.set()
                    assert go_on.wait(10)

        monkeypatch.setattr(files, "_copy", slow)
        body = {"path": str(video), "import_id": "mine"}
        with ThreadPoolExecutor(1) as pool:
            answer = pool.submit(client.post, "/api/sources/import", json=body)
            assert reached.wait(10)
            assert client.get("/api/health").json()["work"] == ["import"]
            assert client.get("/api/sources/importing/mine").json()["progress"] == 0.02
            assert client.delete("/api/sources/importing/mine").status_code == 204
            go_on.set()
            stopped = answer.result(10)
        assert (stopped.status_code, error_code(stopped)) == (409, "cancelled")
        assert steps == [0, 1, 2]
        assert client.get("/api/health").json()["work"] == []
        assert client.get("/api/sources").json() == []
        assert media_files_left() == []
        assert client.delete("/api/sources/importing/mine").status_code == 204

    def test_never_says_where_the_copy_is(
        self, client: TestClient, video: Path, trendknip_home: Path
    ) -> None:
        response = import_path(client, video)

        assert "path" not in response.json()
        assert str(trendknip_home) not in response.text

    @pytest.mark.parametrize("suffix", [".mov", ".mkv", ".m4v", ".webm", ".mp3", ".wav", ".m4a"])
    def test_every_promised_format(self, client: TestClient, tmp_path: Path, suffix: str) -> None:
        file = tmp_path / f"file{suffix}"
        if suffix in (".mp3", ".wav", ".m4a"):
            make_audio(file, duration_s=1)
        elif suffix == ".webm":
            options = ("-c:v", "libvpx", "-deadline", "realtime", "-c:a", "libopus")
            make_video(file, size="160x90", duration_s=1, options=options)
        else:
            make_video(file, size="160x90", duration_s=1)

        response = import_path(client, file)

        assert response.status_code == 201, response.text
        assert response.json()["has_video"] is (suffix not in (".mp3", ".wav", ".m4a"))

    def test_a_link_is_replaced_by_the_file_behind_it(
        self, client: TestClient, video: Path, tmp_path: Path
    ) -> None:
        link = tmp_path / "link.mp4"
        link.symlink_to(video)

        body = import_path(client, link).json()

        source = store.get_source(body["id"])
        assert source is not None
        assert not Path(source.path).is_symlink()

    def test_refuses_what_it_cannot_use(self, client: TestClient, tmp_path: Path) -> None:
        text = tmp_path / "notes.txt"
        text.write_text("hello")
        fake = tmp_path / "fake.mp4"
        fake.write_text("hello")
        folder = tmp_path / "folder.mp4"
        folder.mkdir()
        silent = tmp_path / "silent.mp4"
        run_ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64:d=1", str(silent))

        cases = {
            text: (415, "unsupported_format"),
            fake: (422, "unreadable_media"),
            folder: (422, "unreadable_media"),
            silent: (422, "no_audio"),
            tmp_path / "missing.mp4": (422, "unreadable_media"),
            "relative.mp4": (422, "unreadable_media"),
            "/tmp/null\x00.mp4": (422, "unreadable_media"),
        }
        for path, expected in cases.items():
            response = import_path(client, path)
            assert (response.status_code, error_code(response)) == expected, path

        assert client.get("/api/sources").json() == []
        assert media_files_left() == []

    def test_a_playlist_with_another_name_is_refused(
        self, client: TestClient, video: Path, tmp_path: Path
    ) -> None:
        playlist = tmp_path / "video.mp4"
        playlist.write_text(
            f"#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\n{video}\n#EXT-X-ENDLIST\n"
        )

        assert error_code(import_path(client, playlist)) == "unreadable_media"

    def test_a_full_disk(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        usage = type("Usage", (), {"free": disk.RESERVE_BYTES})
        monkeypatch.setattr(files.shutil, "disk_usage", lambda _: usage)
        # On a Mac a copy on the same disk takes no space.
        monkeypatch.setattr(files, "_clone", lambda *_: False)

        response = import_path(client, video)

        assert (response.status_code, error_code(response)) == (507, "disk_full")
        detail = response.json()["detail"]
        assert detail["needed_bytes"] == video.stat().st_size + disk.RESERVE_BYTES
        assert detail["free_bytes"] == disk.RESERVE_BYTES
        assert media_files_left() == []

    @pytest.mark.parametrize("name", ["recording.webm", "recording.mkv"])
    def test_a_recording_without_a_length(
        self, client: TestClient, tmp_path: Path, name: str
    ) -> None:
        """What a browser or a streaming program writes."""
        codecs = ("-c:v", "libvpx", "-deadline", "realtime", "-c:a", "libopus", "-live", "1")
        if name.endswith("mkv"):
            codecs = ("-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-live", "1")
        file = make_video(tmp_path / name, size="160x90", duration_s=2, options=codecs)
        assert ffmpeg.probe(file).duration_s == 0

        response = import_path(client, file)

        assert response.status_code == 201, response.text
        assert response.json()["duration_s"] == pytest.approx(2, abs=0.1)
        source = store.get_source(response.json()["id"])
        assert source is not None
        assert response.json()["size_bytes"] == Path(source.path).stat().st_size
        folder = paths.source_media_dir(source.id)
        assert [p.name for p in folder.glob("[!.]*") if p.suffix == file.suffix] == [
            f"source{file.suffix}"
        ]

    def test_a_growing_file_is_not_followed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        growing = tmp_path / "growing.mp4"
        growing.write_bytes(b"x" * 10)
        monkeypatch.setattr(files, "_clone", lambda *_: False)
        monkeypatch.setattr(files, "CHUNK_BYTES", 4)
        monkeypatch.setattr(files, "check_space", lambda *_: None)
        seen: list[float] = []

        def grow(fraction: float) -> None:
            seen.append(fraction)
            with growing.open("ab") as handle:
                handle.write(b"y" * 100)

        files._copy(growing, tmp_path / "copy.mp4", grow)

        assert (tmp_path / "copy.mp4").read_bytes() == b"x" * 10
        assert seen == [0.4, 0.8, 1.0]

    def test_a_locked_original_gives_a_copy_that_can_be_moved(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Pretends to be macOS, where a clone copies the locked state too."""
        original, target = tmp_path / "a.mp4", tmp_path / "b.mp4"
        original.write_bytes(b"x")
        flags: list[tuple[Path, int]] = []

        class Library:
            def clonefile(self, source: bytes, destination: bytes, _: int) -> int:
                Path(destination.decode()).write_bytes(Path(source.decode()).read_bytes())
                Path(destination.decode()).chmod(0o444)
                return 0

        monkeypatch.setattr(files.sys, "platform", "darwin")
        monkeypatch.setattr(files.ctypes, "CDLL", lambda _: Library())
        monkeypatch.setattr(
            files.os, "chflags", lambda path, value: flags.append((path, value)), raising=False
        )

        assert files._clone(original, target)

        assert flags == [(target, 0)]
        assert target.stat().st_mode & 0o200

    def test_large_imports_do_not_hold_up_other_requests(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        release = threading.Event()
        started = threading.Event()

        def slow_copy(original: Path, target: Path, progress: object) -> None:
            started.set()
            assert release.wait(20)
            shutil.copyfile(original, target)

        monkeypatch.setattr(files, "_copy", slow_copy)
        # More than the server has threads for its small work.
        with ThreadPoolExecutor(40) as pool:
            imports = [pool.submit(import_path, client, video) for _ in range(40)]
            try:
                assert started.wait(10)
                time.sleep(0.5)
                begin = time.monotonic()
                assert client.get("/api/sources").status_code == 200
                assert time.monotonic() - begin < 2
            finally:
                release.set()
            assert {done.result().status_code for done in imports} == {201}


class TestUpload:
    def test_streams_a_file(self, client: TestClient, video: Path) -> None:
        with video.open("rb") as handle:
            response = client.post(
                "/api/sources/upload",
                data={"other": "field"},
                files={"file": ("../Ünïcode naam.MP4", handle, "video/mp4")},
            )

        assert response.status_code == 201, response.text
        assert response.json()["filename"] == "Ünïcode naam.MP4"
        source = store.get_source(response.json()["id"])
        assert source is not None
        assert Path(source.path).read_bytes() == video.read_bytes()

    def test_refuses_other_files_and_forms(self, client: TestClient) -> None:
        text = client.post("/api/sources/upload", files={"file": ("notes.txt", b"hello")})
        empty = client.post("/api/sources/upload", data={"file": "no file"}, files={"x": b"y"})
        json = client.post("/api/sources/upload", json={})

        assert (text.status_code, error_code(text)) == (415, "unsupported_format")
        assert (empty.status_code, error_code(empty)) == (422, "unreadable_media")
        assert (json.status_code, error_code(json)) == (422, "unreadable_media")
        assert media_files_left() == []

    def test_a_broken_off_upload_leaves_nothing(self, client: TestClient) -> None:
        body = b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.mp4"\r\n\r\nhalf'

        response = client.post(
            "/api/sources/upload",
            content=body,
            headers={"Content-Type": "multipart/form-data; boundary=b"},
        )

        assert response.status_code == 422
        assert media_files_left() == []


class TestLinkedFile:
    async def test_keeps_what_is_known_about_the_video(
        self, initialised_db: int, video: Path
    ) -> None:
        pending = store.create_source(
            Source(
                id=new_id(),
                type="youtube",
                path="",
                title="Title from the feed",
                channel="Channel",
                url="https://youtu.be/abc",
                video_id="abc",
                file_state="pending",
            )
        )
        progress: list[float] = []

        source = await run_import(ImportRequest(path=video, source=pending), progress.append)

        assert store.get_source(pending.id) == source
        assert (source.title, source.channel) == ("Title from the feed", "Channel")
        assert (source.type, source.video_id) == ("youtube", "abc")
        assert (source.file_state, source.filename) == ("present", "Mijn video.mp4")
        assert source.duration_s == pytest.approx(3, abs=0.1)
        assert progress[-1] == 1.0

    async def test_a_bad_file_keeps_the_old_one(
        self, initialised_db: int, video: Path, tmp_path: Path
    ) -> None:
        source = await run_import(ImportRequest(path=video))
        fake = tmp_path / "fake.mp4"
        fake.write_text("hello")

        with pytest.raises(files.ImportFailed):
            await run_import(ImportRequest(path=fake, source=source))

        assert Path(source.path).read_bytes() == video.read_bytes()

    def test_one_importer_per_request(self) -> None:
        source = Source(id="x", type="youtube", path="")
        requests = {
            "local_file": ImportRequest(path=Path("/x.mp4")),
            "linked_file": ImportRequest(path=Path("/x.mp4"), source=source),
        }

        for name, request in requests.items():
            assert [i.id for i in IMPORTERS if i.can_handle(request)] == [name]


class TestSubtitles:
    @pytest.fixture
    def source_id(self, client: TestClient, video: Path) -> str:
        return import_path(client, video).json()["id"]

    @pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
    def test_any_usual_encoding(
        self, client: TestClient, source_id: str, tmp_path: Path, encoding: str
    ) -> None:
        file = tmp_path / "subs.SRT"
        file.write_bytes(SRT.replace("daar", "café").replace("\n", "\r\n").encode(encoding))

        response = client.post(f"/api/sources/{source_id}/subtitles", json={"path": str(file)})

        assert response.status_code == 200, response.text
        source = store.get_source(source_id)
        assert source is not None
        assert source.subtitles_path is not None
        stored = Path(source.subtitles_path)
        assert paths.is_inside(stored, paths.source_media_dir(source_id))
        assert "Hallo café." in stored.read_text(encoding="utf-8")

    def test_refuses_other_files(self, client: TestClient, source_id: str, tmp_path: Path) -> None:
        (tmp_path / "text.srt").write_text("no times here")
        (tmp_path / "subs.vtt").write_text(SRT)

        for name in ("text.srt", "subs.vtt", "missing.srt"):
            response = client.post(
                f"/api/sources/{source_id}/subtitles", json={"path": str(tmp_path / name)}
            )
            assert (response.status_code, error_code(response)) == (422, "bad_subtitles")


class TestDelete:
    def test_removes_everything_but_the_exports(
        self, client: TestClient, video: Path, tmp_path: Path
    ) -> None:
        source_id = import_path(client, video).json()["id"]
        job = store.create_job(Job(id=new_id(), source_id=source_id, status="done"))
        clip = Clip(id=new_id(), job_id=job.id, start_s=0, end_s=1)
        store.replace_clips(job.id, [clip])
        paths.job_work_dir(job.id).mkdir(parents=True)
        exported = tmp_path / "clip.mp4"
        exported.touch()
        store.create_export(Export(id=new_id(), clip_id=clip.id, path=str(exported)))

        assert client.delete(f"/api/sources/{source_id}").status_code == 204

        assert client.get(f"/api/sources/{source_id}").status_code == 404
        assert store.get_job(job.id) is None
        assert store.get_clip(clip.id) is None
        assert not paths.source_media_dir(source_id).exists()
        assert not paths.job_work_dir(job.id).exists()
        assert exported.exists()

    def test_names_posts_that_still_wait(self, client: TestClient, video: Path) -> None:
        source_id = import_path(client, video).json()["id"]
        job = store.create_job(Job(id=new_id(), source_id=source_id, status="done"))
        store.replace_clips(job.id, [Clip(id="clip", job_id=job.id, start_s=0, end_s=1)])

        def post(name: str, clip_id: str = "clip", **changes: Any) -> Publication:
            own = {"id": name, "batch_id": "b", "clip_id": clip_id, "clip_title": "Clip"}
            own |= {"export_id": "e", "integration_id": "i", "channel_name": "Kanaal"}
            own |= {"provider": "youtube", "mode": "schedule", "content": "Tekst"}
            return Publication(**own | changes)

        publish_store.create(
            [
                post("later", status="scheduled", scheduled_at="2099-01-02T10:00:00+00:00"),
                post("sooner", status="scheduled", scheduled_at="2099-01-01T10:00:00+00:00"),
                post("draft", status="draft", mode="draft", created_at="2026-01-01T00:00:00+00:00"),
                post("past", status="scheduled", scheduled_at="2020-01-01T10:00:00+00:00"),
                post("online", status="published"),
                post("failed", status="failed"),
                post("other", clip_id="clip of another project", status="draft"),
            ]
        )

        posts = client.get(f"/api/sources/{source_id}/posts").json()

        assert [item["id"] for item in posts] == ["draft", "sooner", "later"]
        assert posts[1]["channel_name"] == "Kanaal"
        assert client.get("/api/sources/nope/posts").status_code == 404
        # The project goes, the posts stay in the calendar.
        assert client.delete(f"/api/sources/{source_id}").status_code == 204
        assert len(publish_store.list_all()) == 7

    @pytest.mark.parametrize("status", ["queued", "running"])
    def test_not_while_a_job_runs(self, client: TestClient, video: Path, status) -> None:
        source_id = import_path(client, video).json()["id"]
        store.create_job(Job(id=new_id(), source_id=source_id, status=status))

        response = client.delete(f"/api/sources/{source_id}")

        assert (response.status_code, error_code(response)) == (409, "busy")
        assert client.get(f"/api/sources/{source_id}").status_code == 200


class TestPlayer:
    def job_of(self, client: TestClient, path: Path) -> Job:
        source_id = import_path(client, path).json()["id"]
        return store.create_job(Job(id=new_id(), source_id=source_id, status="done"))

    def wait_for_video(self, client: TestClient, job: Job) -> str:
        for _ in range(150):
            body = client.get(f"/api/jobs/{job.id}/media").json()
            if body["video_url"]:
                return body["video_url"]
            assert 0 <= body["progress"] <= 1
            time.sleep(0.1)
        raise AssertionError("no playable copy")

    def test_plays_the_original_with_ranges(self, client: TestClient, video: Path) -> None:
        url = client.get(f"/api/jobs/{self.job_of(client, video).id}/media").json()["video_url"]

        # A player sends no token.
        client.headers.pop(TOKEN_HEADER)
        whole = client.get(url)
        part = client.get(url, headers={"Range": "bytes=100-199"})

        assert whole.content == video.read_bytes()
        assert whole.headers["content-type"] == "video/mp4"
        assert whole.headers["accept-ranges"] == "bytes"
        assert part.status_code == 206
        assert part.content == video.read_bytes()[100:200]

    def test_needs_a_signature(self, client: TestClient, video: Path) -> None:
        job = self.job_of(client, video)
        url = client.get(f"/api/jobs/{job.id}/media").json()["video_url"]

        assert client.get(f"/media/source/{job.id}").status_code == 403
        assert client.get(url.replace(job.id, job.source_id)).status_code == 403

    def test_an_unplayable_video_gets_a_copy(self, client: TestClient, tmp_path: Path) -> None:
        options = ("-c:v", "libx265", "-preset", "ultrafast", "-c:a", "libopus")
        hevc = make_video(tmp_path / "in.mkv", size="1920x1080", duration_s=2, options=options)
        job = self.job_of(client, hevc)

        content = client.get(self.wait_for_video(client, job)).content

        copy = tmp_path / "copy.mp4"
        copy.write_bytes(content)
        info = ffmpeg.probe(copy)
        assert previews.is_playable(info)
        assert (info.width, info.height) == (1280, 720)
        assert info.duration_s == pytest.approx(2, abs=0.1)

    def test_a_video_with_two_languages_plays_the_one_that_is_exported(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        job = self.job_of(client, two_tracks(tmp_path / "two.mp4", default=1))

        content = client.get(self.wait_for_video(client, job)).content

        copy = tmp_path / "copy.mp4"
        copy.write_bytes(content)
        assert ffmpeg.probe(copy).audio_count == 1
        assert pitch_of(samples_of(copy)) == pytest.approx(1000, abs=20)

    def test_a_file_outside_the_media_folder_is_never_served(
        self, client: TestClient, video: Path
    ) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path=str(video)))
        url = client.app.state.security.sign(f"/media/source/{source.id}")

        response = client.get(url)

        assert (response.status_code, error_code(response)) == (404, "media_missing")

    def test_thumbnail(self, client: TestClient, video: Path, tmp_path: Path) -> None:
        sign = client.app.state.security.sign
        job = self.job_of(client, video)
        sound = self.job_of(client, make_audio(tmp_path / "sound.mp3", duration_s=1))

        picture = client.get(sign(f"/media/thumbnail/{job.id}"))

        assert picture.headers["content-type"] == "image/jpeg"
        assert picture.content.startswith(b"\xff\xd8")
        assert picture.headers["cache-control"] == "private, max-age=3600"
        assert client.get(sign(f"/media/thumbnail/{sound.id}")).status_code == 404

    def test_a_picture_keeps_its_address_until_the_video_is_another(
        self, client: TestClient, video: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The list of projects asks again every moment while something runs."""
        job = self.job_of(client, video)

        def address(now: float) -> str:
            monkeypatch.setattr("trendknip.security.time.time", lambda: now)
            return client.get("/api/jobs").json()[0]["thumbnail_url"]

        first = address(1_800_000_000)
        assert {address(1_800_000_000 + 1.5 * step) for step in range(6)} == {first}

        source = store.get_source(job.source_id)
        store.update_source(replace(source, size_bytes=source.size_bytes + 1))
        assert address(1_800_000_009) != first

    def test_the_thumbnail_outlives_the_video(self, client: TestClient, video: Path) -> None:
        sign = client.app.state.security.sign
        job = self.job_of(client, video)
        source = store.get_source(job.source_id)
        Path(source.path).unlink()
        store.update_source(replace(source, file_state="removed"))

        url = client.get(f"/api/jobs/{job.id}").json()["thumbnail_url"]

        assert client.get(url).status_code == 200
        assert client.get(sign(f"/media/source/{job.id}")).status_code == 404

    def test_never_serves_a_picture_from_outside_the_media_folder(
        self, client: TestClient, tmp_path: Path
    ) -> None:
        (tmp_path / "thumbnail.jpg").write_bytes(b"private")
        source = store.create_source(
            Source(id=new_id(), type="upload", path=str(tmp_path / "a.mp4"), has_video=True)
        )
        url = client.app.state.security.sign(f"/media/thumbnail/{source.id}")
        assert client.get(url).status_code == 404


class TestPreviewArguments:
    def info(self, **changes) -> ffmpeg.MediaInfo:
        values = {
            "path": Path("x"),
            "duration_s": 1,
            "has_video": True,
            "has_audio": True,
            "container": "mov,mp4,m4a,3gp,3g2,mj2",
            "video_codec": "h264",
            "audio_codec": "aac",
            "pixel_format": "yuv420p",
        }
        return ffmpeg.MediaInfo(**(values | changes))

    def test_what_every_webview_plays(self) -> None:
        assert previews.is_playable(self.info())
        assert not previews.is_playable(self.info(container="matroska,webm"))
        assert not previews.is_playable(self.info(video_codec="hevc"))
        assert not previews.is_playable(self.info(pixel_format="yuv420p10le"))
        assert not previews.is_playable(self.info(audio_codec="pcm_s16le"))
        sound = {"has_video": False, "video_codec": None}
        assert previews.is_playable(self.info(container="mp3", audio_codec="mp3", **sound))
        assert previews.is_playable(self.info(container="wav", audio_codec="pcm_s16le", **sound))
        assert not previews.is_playable(self.info(audio_codec="alac", **sound))

    def test_only_what_is_needed_is_encoded_again(self) -> None:
        args = previews.preview_args(self.info(container="matroska,webm", audio_codec="opus"))

        assert args[args.index("-c:v") + 1] == "copy"
        assert args[args.index("-c:a") + 1] == "aac"


def test_storage(client: TestClient, video: Path, trendknip_home: Path) -> None:
    import_path(client, video)
    (paths.exports_dir() / "clip.mp4").write_bytes(b"x" * 1000)

    body = client.get("/api/storage").json()

    assert body["root"] == str(paths.root())
    assert body["free_bytes"] > 0
    assert body["media_bytes"] >= video.stat().st_size
    assert body["exports_bytes"] == 1000
    assert body["models_bytes"] == 0
