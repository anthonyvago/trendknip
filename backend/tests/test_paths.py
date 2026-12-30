"""Filesystem layout resolution."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from trendknip import paths


def test_home_override_is_honoured(trendknip_home: Path) -> None:
    assert paths.root() == trendknip_home.resolve()


def test_override_is_read_per_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(paths.ENV_HOME, str(tmp_path / "first"))
    first = paths.root()
    monkeypatch.setenv(paths.ENV_HOME, str(tmp_path / "second"))
    assert paths.root() != first


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        ("darwin", "Library/Application Support/TrendKnip"),
        ("win32", "Roaming/TrendKnip"),
        ("linux", ".local/share/TrendKnip"),
    ],
)
def test_platform_defaults(
    platform: str, expected: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(paths.ENV_HOME, raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    assert paths.root() == (tmp_path / expected).resolve()


def test_ensure_layout_creates_every_directory() -> None:
    paths.ensure_layout()
    for directory in (paths.media_dir(), paths.work_dir(), paths.exports_dir(), paths.logs_dir()):
        assert directory.is_dir()


class TestIsInside:
    def test_accepts_a_child(self, tmp_path: Path) -> None:
        assert paths.is_inside(tmp_path / "a" / "b.mp4", tmp_path)

    def test_rejects_traversal(self, tmp_path: Path) -> None:
        assert not paths.is_inside(tmp_path / "a" / ".." / ".." / "etc", tmp_path)

    @pytest.mark.skipif(sys.platform == "win32", reason="symlinks need extra rights on Windows")
    def test_rejects_a_symlink_that_points_out(self, tmp_path: Path) -> None:
        inside = tmp_path / "inside"
        inside.mkdir()
        outside = tmp_path / "outside.txt"
        outside.write_text("x")
        (inside / "link").symlink_to(outside)
        assert not paths.is_inside(inside / "link", inside)
