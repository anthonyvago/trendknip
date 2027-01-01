"""Shared pytest fixtures.

The central concern here is isolation: nothing in the test suite may touch the
user's real data directory or their real OS keyring.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import publish_fixtures
import pytest
from fake_postiz import FakePostiz

from trendknip import config, db, models, paths, system
from trendknip.create.voices import fetching
from trendknip.importers import refusals
from trendknip.publish.sender import sender

#: No test may get the voices for real, also not in a backend that it starts.
os.environ[fetching.ENV_OFF] = "1"

#: The smallest real models, kept between runs.
MODEL_CACHE = Path(tempfile.gettempdir()) / "trendknip-test-models"


@pytest.fixture(autouse=True)
def trendknip_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point TRENDKNIP_HOME at a throwaway directory for every test."""
    home = tmp_path / "trendknip_home"
    monkeypatch.setenv(paths.ENV_HOME, str(home))
    db.reset_connections()
    system.report.cache_clear()
    refusals._rests.clear()
    yield home
    db.reset_connections()


@pytest.fixture
def initialised_db(trendknip_home: Path) -> int:
    """An TrendKnip home with the schema migrated up to date."""
    return db.init()


class FakeKeyring:
    """In-memory stand-in for the OS keyring."""

    def __init__(self, *, failing: bool = False) -> None:
        self.store: dict[tuple[str, str], str] = {}
        self.failing = failing

    def get_password(self, service: str, key: str) -> str | None:
        if self.failing:
            raise RuntimeError("keyring backend unavailable")
        return self.store.get((service, key))

    def set_password(self, service: str, key: str, value: str) -> None:
        if self.failing:
            raise RuntimeError("keyring backend unavailable")
        self.store[(service, key)] = value

    def delete_password(self, service: str, key: str) -> None:
        if self.failing:
            raise RuntimeError("keyring backend unavailable")
        self.store.pop((service, key), None)


@pytest.fixture
def fake_keyring(monkeypatch: pytest.MonkeyPatch) -> FakeKeyring:
    """Replace the keyring backend with a working in-memory one."""
    kr = FakeKeyring()
    monkeypatch.setattr(config, "_keyring", lambda: kr)
    return kr


@pytest.fixture
def no_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate a machine with no usable keyring backend."""
    monkeypatch.setattr(config, "_keyring", lambda: None)


@pytest.fixture
def failing_keyring(monkeypatch: pytest.MonkeyPatch) -> FakeKeyring:
    """A keyring backend that is present but raises on every operation.

    Distinct from `no_keyring`: this is the machine where a backend exists and
    is broken, which must surface as a clear error rather than a crash.
    """
    kr = FakeKeyring(failing=True)
    monkeypatch.setattr(config, "_keyring", lambda: kr)
    return kr


@pytest.fixture
def fake_postiz(
    trendknip_home: Path, fake_keyring: FakeKeyring, monkeypatch: pytest.MonkeyPatch
) -> Iterator[FakePostiz]:
    """A Postiz server the app is connected to."""
    publish_fixtures.stand_ins(monkeypatch.setattr)
    with FakePostiz() as fake:
        publish_fixtures.use_server(fake.address)
        yield fake
        sender.wait()


@pytest.fixture(scope="session")
def cached_models() -> Path:
    """A folder with real models. Skips the test when they cannot be downloaded."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(paths.ENV_HOME, str(MODEL_CACHE))
        try:
            models.ensure("tiny")
            models.ensure("face_landmarker")
        except models.ModelDownloadError as exc:
            pytest.skip(f"The models cannot be downloaded: {exc}")
        return paths.models_dir()
