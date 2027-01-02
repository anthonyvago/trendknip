"""Where finished clips go."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import config, paths, videos_folder


@pytest.fixture
def user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A user whose system knows a folder for videos."""
    videos = tmp_path / "OneDrive" / "Video's"
    videos.mkdir(parents=True)
    monkeypatch.setattr(videos_folder, "find", lambda: videos if videos.is_dir() else None)
    return videos


class TestFind:
    @pytest.fixture(autouse=True)
    def home(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        monkeypatch.delenv(paths.ENV_HOME, raising=False)
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
        return tmp_path

    def test_on_a_mac(self, home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "platform", "darwin")
        assert videos_folder.find() is None
        (home / "Movies").mkdir()
        assert videos_folder.find() == home / "Movies"

    @pytest.mark.parametrize("name", ["Video's", "Vidéos"])
    def test_moved_on_linux(self, home: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
        monkeypatch.setattr(sys, "platform", "linux")
        (home / ".config").mkdir()
        (home / ".config/user-dirs.dirs").write_text(
            f'# comment\nXDG_MUSIC_DIR="$HOME/M"\nXDG_VIDEOS_DIR="$HOME/{name}"\n', "utf-8"
        )
        assert videos_folder.find() is None
        (home / name).mkdir()
        assert videos_folder.find() == home / name

    @pytest.mark.skipif(sys.platform != "win32", reason="asks Windows itself")
    def test_on_windows(self) -> None:
        found = videos_folder.find()
        assert found is None or found.is_dir()
        assert videos_folder._from_windows().is_absolute()

    def test_trials_stay_out_of_the_folders_of_the_user(
        self, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (home / "Videos").mkdir()
        monkeypatch.setenv(paths.ENV_HOME, str(home / "trial"))
        assert videos_folder.find() is None


def saved(**export: object) -> None:
    paths.ensure_layout()
    paths.config_path().write_text(json.dumps({"version": 2, "export": export}), "utf-8")


class TestChoice:
    def test_a_new_installation(self, trendknip_home: Path, user: Path) -> None:
        export = config.load().export
        assert config.export_folder(export) == user / "TrendKnip"
        assert config.suggested_export_folder(export) is None

    def test_a_new_installation_without_such_a_folder(self, trendknip_home: Path) -> None:
        assert config.export_folder(config.load().export) == paths.exports_dir()

    def test_an_existing_user_keeps_the_folder_and_is_asked_once(
        self, trendknip_home: Path, user: Path
    ) -> None:
        saved(pauses="all")
        export = config.load().export
        assert config.export_folder(export) == paths.exports_dir()
        assert config.suggested_export_folder(export) == user / "TrendKnip"

        # Saving something else does not answer the question.
        config.update(lambda settings: settings)
        assert config.suggested_export_folder(config.load().export)

        for answer, folder in (("app", paths.exports_dir()), ("videos", user / "TrendKnip")):
            saved(default_folder=answer)
            assert config.export_folder(config.load().export) == folder
            assert config.suggested_export_folder(config.load().export) is None

    def test_a_folder_the_user_chose_stays(self, trendknip_home: Path, user: Path) -> None:
        saved(directory="/mnt/clips")
        export = config.load().export
        assert config.export_folder(export) == Path("/mnt/clips")
        assert config.suggested_export_folder(export) is None


class TestInTheInterface:
    @pytest.fixture
    def client(self, trendknip_home: Path, user: Path):
        with make_client() as client:
            yield client

    def test_the_settings_say_where(self, client: TestClient, user: Path) -> None:
        shown = client.get("/api/settings").json()["export_folder"]
        assert shown == {"path": str(user / "TrendKnip"), "suggested": None}
        # Not a setting, so it is ignored when it comes back.
        answer = client.put("/api/settings", json={"export_folder": {"path": "/etc"}})
        assert answer.json()["export_folder"] == shown

    def test_opening_it(self, client: TestClient, user: Path) -> None:
        folder = user / "TrendKnip"
        assert client.post("/api/exports/folder").json() == {"show": str(folder)}
        assert folder.is_dir()
        (folder / "a.mp4").write_bytes(b"x")
        assert client.post("/api/exports/folder").json() == {"show": str(folder / "a.mp4")}

    def test_a_drive_that_is_gone(self, client: TestClient, tmp_path: Path) -> None:
        gone = tmp_path / "gone" / "clips"
        client.put("/api/settings", json={"export": {"directory": str(gone)}})
        answer = client.post("/api/exports/folder")
        assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "folder_unavailable")
        assert not gone.parent.exists()
