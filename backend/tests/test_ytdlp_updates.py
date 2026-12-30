"""Updates of yt-dlp from an imitation of PyPI."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from helpers import add_feed_video, enable_youtube_import, make_client

from trendknip import app as app_module
from trendknip import config, rights
from trendknip.db import store
from trendknip.db.models import Job, Source, new_id
from trendknip.importers.youtube_ytdlp import download_stage
from trendknip.importers.ytdlp_engine import in_use
from trendknip.updates import ytdlp

FAKE = Path(__file__).parent / "fake_ytdlp"
BUNDLED = ytdlp.bundled_version()


def wheel(name: str, version: str, files: dict[str, str], metadata: str = "") -> bytes:
    info = f"{name}-{version}.dist-info"
    files = files | {f"{info}/METADATA": f"Metadata-Version: 2.4\nName: {name}\n{metadata}"}
    record = "".join(
        f"{path},sha256="
        + base64.urlsafe_b64encode(hashlib.sha256(text.encode()).digest()).rstrip(b"=").decode()
        + f",{len(text)}\n"
        for path, text in files.items()
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, text in (files | {f"{info}/RECORD": f"{record}{info}/RECORD,,\n"}).items():
            # A fixed date, because the same wheel is built for its hash and its download.
            archive.writestr(zipfile.ZipInfo(path), text)
    return buffer.getvalue()


class FakePyPI:
    def __init__(self) -> None:
        self.latest = "2099.1.1"
        self.reported_version: str | None = None
        self.code = (FAKE / "yt_dlp" / "__init__.py").read_text(encoding="utf-8")
        self.wrong_hash_for = ""
        self.host = "files.pythonhosted.org"
        self.offline = False
        self.requests: list[str] = []

    def _wheel(self, name: str, version: str) -> bytes:
        if name == "yt_dlp_ejs":
            return wheel(name, version, {"yt_dlp_ejs/__init__.py": f'version = "{version}"\n'})
        module = f'__version__ = "{self.reported_version or version}"\n'
        files = {"yt_dlp/__init__.py": self.code, "yt_dlp/version.py": module}
        needs = "Requires-Dist: requests; extra == 'default'\n"
        return wheel(
            name,
            version,
            files,
            f"{needs}Requires-Dist: yt-dlp-ejs==9.9.9; extra == 'default'\n",
        )

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if self.offline:
            raise httpx.ConnectError("no network")
        if request.url.host == "files.pythonhosted.org":
            name, version, *_ = request.url.path.rsplit("/", 1)[-1].split("-")
            return httpx.Response(200, content=self._wheel(name, version))

        _, _, project, *rest = request.url.path.split("/")
        name = project.replace("-", "_")
        version = rest[0] if rest[0] != "json" else self.latest
        digest = hashlib.sha256(self._wheel(name, version)).hexdigest()
        filename = f"{name}-{version}-py3-none-any.whl"
        source = {"packagetype": "sdist", "filename": "x.tar.gz", "yanked": False}
        built = {
            "packagetype": "bdist_wheel",
            "filename": filename,
            "yanked": False,
            "url": f"https://{self.host}/packages/{filename}",
            "digests": {"sha256": "0" * 64 if project == self.wrong_hash_for else digest},
        }
        return httpx.Response(200, json={"info": {"version": version}, "urls": [source, built]})


@pytest.fixture
def pypi(monkeypatch: pytest.MonkeyPatch) -> FakePyPI:
    fake = FakePyPI()
    monkeypatch.setattr(ytdlp, "_client", lambda: httpx.Client(transport=httpx.MockTransport(fake)))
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
    for _ in range(200):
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
        self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = tmp_path / "calls.txt"
        monkeypatch.setenv("FAKE_YTDLP_CALLS", str(calls))
        enable_youtube_import()
        add_feed_video("good-video1")
        run(client, "update")

        source = rights.source_for_video("good-video1", "own")
        result = await download_stage(
            source, on_progress=lambda _: None, is_cancelled=lambda: False
        )

        assert result.file_state == "present"
        assert calls.read_text().split() == ["extract", "download"]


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

    def test_version_that_does_not_load(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.code = "raise ImportError('broken')\n"

        assert self.failed_update(client) == "update_test_failed"

    def test_version_that_refuses_our_options(self, client: TestClient, pypi: FakePyPI) -> None:
        pypi.code += "\n    def __enter__(self):\n        raise ValueError('unknown option')\n"

        assert self.failed_update(client) == "update_test_failed"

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

    @pytest.mark.parametrize("damage", ["missing", "changed", "state"])
    def test_damage_falls_back_to_the_bundled_version(
        self, client: TestClient, damage: str
    ) -> None:
        file = ytdlp._root() / "2099.1.1" / "yt_dlp" / "__init__.py"
        if damage == "missing":
            file.unlink()
        elif damage == "changed":
            file.write_text(file.read_text() + "# changed\n")
        else:
            ytdlp._state_path().write_text('{"active": "../../x"}')

        assert ytdlp.library() is None
        assert client.get("/api/updates").json()["ytdlp"]["active"] == BUNDLED
        assert run(client, "update")["active"] == "2099.2.1"

    def test_a_newer_app_wins(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ytdlp, "bundled_version", lambda: "2099.1.2")

        assert ytdlp.library() is None


class TestBusy:
    @pytest.mark.parametrize("action", ["update", "rollback"])
    def test_not_during_a_download(self, client: TestClient, action: str) -> None:
        run(client, "update")
        with in_use:
            response = client.post("/api/updates/ytdlp", json={"action": action})

        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "busy"

    def test_not_during_a_job(self, client: TestClient) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))
        store.create_job(Job(id=new_id(), source_id=source.id, status="running"))

        response = client.post("/api/updates/ytdlp", json={"action": "update"})

        assert response.json()["detail"]["code"] == "busy"
        assert run(client, "check")["latest"] == "2099.1.1"


class TestAutomatic:
    @pytest.fixture(autouse=True)
    def same_thread(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Run background work at once, so nothing has to be waited for."""

        class Thread:
            def __init__(self, target, args=(), **_: object) -> None:
                self.start = lambda: target(*args)

        monkeypatch.setattr(ytdlp.threading, "Thread", Thread)

    def test_only_when_the_module_is_on(self, initialised_db: int, pypi: FakePyPI) -> None:
        ytdlp.check_automatically()

        assert pypi.requests == []

    def test_checks_once_a_day(self, initialised_db: int, pypi: FakePyPI) -> None:
        enable_youtube_import()

        ytdlp.check_automatically()
        ytdlp.check_automatically()

        assert len(pypi.requests) == 1
        assert ytdlp.status()["latest"] == "2099.1.1"
        assert ytdlp.status()["active"] == BUNDLED

    def test_can_be_turned_off(self, initialised_db: int, pypi: FakePyPI) -> None:
        enable_youtube_import()
        settings = config.load()
        settings.updates.auto_check = False
        config.save(settings)

        ytdlp.check_automatically()

        assert pypi.requests == []

    def test_installs_but_never_a_version_the_user_left(
        self, initialised_db: int, pypi: FakePyPI
    ) -> None:
        enable_youtube_import()
        settings = config.load()
        settings.updates.auto_download = True
        config.save(settings)

        ytdlp.check_automatically()
        assert ytdlp.status()["active"] == "2099.1.1"

        ytdlp.start("rollback")
        state = json.loads(ytdlp._state_path().read_text())
        ytdlp._state_path().write_text(json.dumps(state | {"checked_at": None}))
        ytdlp.check_automatically()

        assert ytdlp.status()["checked_at"]
        assert ytdlp.status()["active"] == BUNDLED
