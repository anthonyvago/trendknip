"""Updates of yt-dlp from an imitation of PyPI."""

from __future__ import annotations

import errno
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fake_pypi import FakePyPI, client_for
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client

from trendknip import app as app_module
from trendknip import rights
from trendknip.db import store
from trendknip.db.models import Job, Source, new_id
from trendknip.importers import ImportFailed, ImportRequest, run_import, youtube_ytdlp
from trendknip.importers.ytdlp_engine import WorkerError, in_use
from trendknip.updates import ytdlp

VIDEO = "yt_dlp/extractor/youtube/_video.py"
BUNDLED = ytdlp.bundled_version()


@pytest.fixture
def pypi(monkeypatch: pytest.MonkeyPatch) -> FakePyPI:
    fake = FakePyPI()
    monkeypatch.setattr(ytdlp, "_client", lambda: client_for(fake))
    return fake


@pytest.fixture
def client(
    trendknip_home: Path, pypi: FakePyPI, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def run(client: TestClient, action: str) -> dict:
    """Do an action and wait for the end, the way the interface does."""
    response = client.post("/api/updates/ytdlp", json={"action": action})
    assert response.status_code == 202, response.text
    return wait(client)


def wait(client: TestClient) -> dict:
    # Every step starts a new Python, which takes seconds on a busy Windows computer.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        status = client.get("/api/updates").json()["ytdlp"]
        if status["state"] == "idle":
            return status
        time.sleep(0.05)
    raise AssertionError("The action did not end.")


def folders() -> list[str]:
    return sorted(p.name for p in ytdlp._root().iterdir() if p.is_dir())


class TestUpdate:
    def test_starts_with_the_bundled_version(self, client: TestClient) -> None:
        assert client.get("/api/updates").json()["ytdlp"] == {
            "active": BUNDLED,
            "bundled": BUNDLED,
            "latest": None,
            "update_available": False,
            "rejected": False,
            "previous": None,
            "state": "idle",
            "error_code": None,
            "checked_at": None,
        }
        assert ytdlp.library() is None

    def test_check_changes_nothing(self, client: TestClient) -> None:
        status = run(client, "check")

        assert (status["latest"], status["active"]) == ("2099.1.1", BUNDLED)
        assert status["checked_at"]

    def test_update_and_two_steps_back(self, client: TestClient, pypi: FakePyPI) -> None:
        first = run(client, "update")
        pypi.latest = "2099.2.1"
        second = run(client, "update")

        assert (first["active"], first["previous"]) == ("2099.1.1", BUNDLED)
        assert (second["active"], second["previous"]) == ("2099.2.1", "2099.1.1")
        assert ytdlp.library().name == "2099.2.1"

        back = run(client, "rollback")
        assert (back["active"], back["previous"]) == ("2099.1.1", BUNDLED)
        back = run(client, "rollback")
        assert (back["active"], back["previous"]) == (BUNDLED, None)
        assert folders() == []
        # Newer, but the user left it. A later version is welcome again.
        assert (back["update_available"], back["rejected"]) == (True, True)
        pypi.latest = "2099.3.1"
        again = run(client, "check")
        assert (again["update_available"], again["rejected"]) == (True, False)

        refused = client.post("/api/updates/ytdlp", json={"action": "rollback"})
        assert refused.json()["detail"]["code"] == "no_previous_version"

    def test_keeps_two_versions(self, client: TestClient, pypi: FakePyPI) -> None:
        for pypi.latest in ("2099.1.1", "2099.2.1", "2099.3.1"):
            run(client, "update")

        assert folders() == ["2099.2.1", "2099.3.1"]

    def test_nothing_to_do(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.latest = BUNDLED

        status = run(client, "update")

        assert (status["active"], status["error_code"]) == (BUNDLED, None)
        assert len(pypi.requests) == 1

    async def test_a_download_uses_the_new_version(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[Path] = []

        async def worker(*_: object, library: Path, **__: object) -> None:
            seen.append(library)
            raise WorkerError("youtube_refused", "")

        monkeypatch.setattr(youtube_ytdlp, "run_worker", worker)
        enable_youtube_import()
        add_feed_video("good-video1")
        run(client, "update")

        source = rights.source_for_video("good-video1", "own")

        with pytest.raises(ImportFailed):
            await run_import(ImportRequest(source=source))

        assert [folder.name for folder in seen] == ["2099.1.1"]


class TestFailure:
    """Whatever goes wrong, the version in use stays in use."""

    @pytest.fixture(autouse=True)
    def installed(self, client: TestClient, pypi: FakePyPI) -> None:
        run(client, "update")
        pypi.latest = "2099.2.1"

    def failed_update(self, client: TestClient) -> str:
        status = run(client, "update")
        assert status["active"] == "2099.1.1"
        assert folders() == ["2099.1.1"]
        return status["error_code"]

    @pytest.mark.parametrize("project", ["yt-dlp", "yt-dlp-ejs"])
    def test_wrong_hash(self, client: TestClient, pypi: FakePyPI, project: str) -> None:
        pypi.wrong_hash_for = project

        assert self.failed_update(client) == "update_bad_hash"

        pypi.wrong_hash_for = ""
        assert run(client, "update")["error_code"] is None

    @pytest.mark.parametrize(
        "change",
        [
            pytest.param(("yt_dlp/__init__.py", "import", "broken import"), id="does not load"),
            pytest.param((VIDEO, "_get_checkok_params", "_get_ok"), id="other method name"),
            pytest.param((VIDEO, "self._extract_player_response(", "self._ask("), id="not called"),
            pytest.param(
                (
                    VIDEO,
                    "def _get_requested_clients(self, url, smuggled_data, is_premium_subscriber):",
                    "def _get_requested_clients(self, url, smuggled_data, is_premium_subscriber):\n"
                    "        return ['tv', 'mweb']",
                ),
                id="asks two players",
            ),
            pytest.param(
                (VIDEO, "'html5Preference': 'HTML5_PREF_WANTS'", "'racyCheckOk': True"),
                id="confirms elsewhere",
            ),
        ],
    )
    def test_version_that_would_not_stop_at_a_refusal(
        self, client: TestClient, pypi: FakePyPI, change: tuple[str, str, str]
    ) -> None:
        pypi.changes = [change]

        assert self.failed_update(client) == "update_test_failed"

    def test_a_new_player_in_yt_dlp_is_ruled_out_too(
        self, client: TestClient, pypi: FakePyPI
    ) -> None:
        pypi.changes = [(VIDEO, "append_client('web_embedded')", "append_client('ios')")]

        assert run(client, "update")["active"] == "2099.2.1"

    def test_another_version_than_promised(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.reported_version = "2098.1.1"

        assert self.failed_update(client) == "update_test_failed"

    def test_other_download_address(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.host = "example.com"

        assert self.failed_update(client) == "update_failed"
        assert not any("example.com" in url for url in pypi.requests)

    def test_version_that_is_a_path(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.latest = "../../2099.9"

        assert self.failed_update(client) == "update_failed"

    def test_offline(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.offline = True

        assert self.failed_update(client) == "offline"

    @pytest.mark.parametrize("damage", ["missing", "changed", "extra", "state", "type"])
    def test_damage_falls_back_to_the_bundled_version(
        self, client: TestClient, damage: str
    ) -> None:
        file = ytdlp._root() / "2099.1.1" / "yt_dlp" / "__init__.py"
        if damage == "missing":
            file.unlink()
        elif damage == "changed":
            file.write_text(file.read_text() + "# changed\n")
        elif damage == "extra":
            file.with_name("extra.py").touch()
        elif damage == "state":
            ytdlp._state_path().write_text('{"active": "../../x"}')
        else:
            ytdlp._state_path().write_text('{"active": null, "checked_at": 5}')

        assert ytdlp.library() is None
        assert client.get("/api/updates").json()["ytdlp"]["active"] == BUNDLED
        assert run(client, "update")["active"] == "2099.2.1"

    def test_reports_that_the_outcome_was_not_saved(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def write(_: ytdlp.State) -> None:
            raise OSError(errno.ENOSPC, "No space left on device")

        with monkeypatch.context() as patch:
            patch.setattr(ytdlp, "_write", write)
            status = run(client, "update")

        assert (status["active"], status["error_code"]) == ("2099.1.1", "disk_full")
        assert run(client, "update")["error_code"] is None

    def test_a_newer_app_wins(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ytdlp, "bundled_version", lambda: "2099.1.2")

        assert ytdlp.library() is None


@contextmanager
def a_download() -> Iterator[None]:
    assert in_use.join()
    try:
        yield
    finally:
        in_use.leave()


class TestBusy:
    @pytest.mark.parametrize("action", ["update", "rollback"])
    def test_not_during_a_download(self, client: TestClient, action: str) -> None:
        run(client, "update")
        with a_download():
            response = client.post("/api/updates/ytdlp", json={"action": action})

        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "busy"

    def test_not_during_a_job(self, client: TestClient) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))
        store.create_job(Job(id=new_id(), source_id=source.id, status="running"))

        response = client.post("/api/updates/ytdlp", json={"action": "update"})

        assert response.json()["detail"]["code"] == "busy"
        assert run(client, "check")["latest"] == "2099.1.1"


def test_starting_the_app_asks_nothing(client: TestClient, pypi: FakePyPI) -> None:
    """The interface decides when to look for updates (UpdatesProvider.tsx)."""
    enable_youtube_import()
    with make_client() as again:
        assert again.get("/api/updates").json()["ytdlp"]["checked_at"] is None
    assert pypi.requests == []
