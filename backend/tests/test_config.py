"""Settings persistence and secret storage."""

from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError

from trendknip import config, paths


def test_defaults_load_without_a_config_file() -> None:
    settings = config.load()

    assert settings.active_provider == "quick"
    assert settings.whisper.model == "small"
    assert settings.export.loudness_lufs == -14.0
    assert set(settings.providers) == {"ollama"}


def test_settings_round_trip() -> None:
    settings = config.load()
    settings.active_provider = "ollama"
    settings.whisper.model = "large-v3"
    settings.clips.max_clips = 25
    config.save(settings)

    reloaded = config.load()
    assert reloaded.active_provider == "ollama"
    assert reloaded.whisper.model == "large-v3"
    assert reloaded.clips.max_clips == 25


def test_load_falls_back_to_defaults_on_corrupt_file() -> None:
    paths.ensure_layout()
    paths.config_path().write_text("{ not json", encoding="utf-8")

    settings = config.load()

    assert settings.active_provider == "quick"


def test_load_falls_back_to_defaults_on_invalid_values() -> None:
    paths.ensure_layout()
    paths.config_path().write_text('{"clips": {"max_clips": "many"}}', encoding="utf-8")

    assert config.load().clips.max_clips == 10


def write(content: str) -> Path:
    paths.ensure_layout()
    paths.config_path().write_text(content, encoding="utf-8")
    return paths.config_path().with_name("config.json.bad")


def test_one_bad_value_costs_only_that_value() -> None:
    saved = config.Settings()
    saved.general.onboarding_done = True
    saved.whisper.model = "medium"
    raw = saved.model_dump(mode="json")
    raw["updates"]["channel"] = "nightly"  # from a later version of the app
    raw["clips"]["max_clips"] = "many"
    raw["general"]["ai_notice_accepted"] = ["ollama", 5, None]
    raw["active_provider"] = "skynet"
    raw["discover"] = "everything"
    backup = write(json.dumps(raw))

    settings = config.load()

    assert settings.general.onboarding_done is True
    assert settings.general.ai_notice_accepted == [
        "http://localhost:11434",
    ]
    assert settings.whisper.model == "medium"
    assert settings.updates.channel == "stable"
    assert settings.clips.max_clips == 10
    assert settings.active_provider == "quick"
    assert json.loads(backup.read_text()) == raw
    # Repaired once, so the copy is not replaced by a later and lesser one.
    backup.unlink()
    assert config.load() == settings
    assert not backup.exists()


@pytest.mark.parametrize("content", ["{ not json", "", "[]", "null", "\x00\x00"])
def test_a_ruined_file_is_kept_aside(content: str) -> None:
    backup = write(content)
    assert config.load() == config.Settings()
    assert backup.read_text() == content


def test_an_unreadable_file_is_not_an_empty_one(monkeypatch: pytest.MonkeyPatch) -> None:
    before = write('{"whisper": {"model": "medium"}}').with_name("config.json").read_text()

    def refuse(self: Path) -> bytes:
        raise PermissionError(13, "in use")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", refuse)
        with pytest.raises(OSError):
            config.update(lambda settings: settings)
    assert paths.config_path().read_text() == before


def test_simultaneous_changes_are_all_kept() -> None:
    def add(name: str) -> None:
        def change(settings: config.Settings) -> config.Settings:
            settings.general.ai_notice_accepted.append(name)
            return settings

        config.update(change)

    names = [f"service{number}" for number in range(30)]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(add, names))
    assert sorted(config.load().general.ai_notice_accepted) == sorted(names)


def test_a_file_that_is_open_elsewhere_is_replaced_later(monkeypatch: pytest.MonkeyPatch) -> None:
    """What Windows does while a virus scanner looks at the file."""
    replace, refused = os.replace, [PermissionError(13, "in use")] * 3

    def sometimes(source: Path, destination: Path) -> None:
        if refused:
            raise refused.pop()
        replace(source, destination)

    monkeypatch.setattr(os, "replace", sometimes)
    config.save(config.Settings(active_provider="ollama"))
    assert config.load().active_provider == "ollama"


def test_provider_returns_active_by_default() -> None:
    settings = config.load()
    settings.active_provider = "ollama"

    assert settings.provider().model == settings.providers["ollama"].model
    assert settings.provider("ollama").model == ""


def test_unknown_provider_key_is_created_on_demand() -> None:
    settings = config.load()

    created = settings.provider("some-future-vendor")

    assert created.model == ""
    assert "some-future-vendor" in settings.providers


def test_save_is_atomic_leaving_no_temp_file() -> None:
    config.save(config.load())

    leftovers = list(paths.root().glob("*tmp*"))
    assert leftovers == []


class TestSecrets:
    def test_secret_round_trip_via_keyring(self, fake_keyring) -> None:
        config.set_secret("pexels_api_key", "sk-ant-test")

        assert config.get_secret("pexels_api_key") == "sk-ant-test"

    def test_keyring_storage_never_touches_config_file(self, fake_keyring) -> None:
        config.set_secret("pexels_api_key", "sk-ant-test")
        config.save(config.load())

        raw = paths.config_path().read_text(encoding="utf-8")
        assert "sk-ant-test" not in raw

    def test_missing_secret_returns_none(self, fake_keyring) -> None:
        assert config.get_secret("pexels_api_key") is None

    def test_delete_removes_the_secret(self, fake_keyring) -> None:
        config.set_secret("pexels_api_key", "sk-test")
        config.delete_secret("pexels_api_key")

        assert config.get_secret("pexels_api_key") is None

    def test_environment_variable_overrides_stored_secret(
        self, fake_keyring, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        config.set_secret("pexels_api_key", "from-keyring")
        monkeypatch.setenv("TRENDKNIP_SECRET_PEXELS_API_KEY", "from-env")

        assert config.get_secret("pexels_api_key") == "from-env"


class TestSecretsWithoutKeyring:
    """No keyring means no storage. Never a quiet fallback to readable text."""

    def test_set_raises_and_writes_nothing(self, no_keyring) -> None:
        with pytest.raises(config.SecretStorageError):
            config.set_secret("pexels_api_key", "sk-plaintext")
        config.save(config.load())
        assert "sk-plaintext" not in paths.config_path().read_text(encoding="utf-8")

    def test_get_returns_none(self, no_keyring) -> None:
        assert config.get_secret("pexels_api_key") is None

    def test_a_broken_keyring_raises_on_write(self, failing_keyring) -> None:
        with pytest.raises(config.SecretStorageError) as caught:
            config.set_secret("pexels_api_key", "sk-pexels")
        assert "sk-pexels" not in str(caught.value)

    def test_a_broken_keyring_reads_as_unset(self, failing_keyring) -> None:
        assert config.get_secret("pexels_api_key") is None

    def test_unknown_names_are_refused(self, fake_keyring) -> None:
        with pytest.raises(ValueError):
            config.set_secret("aws", "x")


def test_config_file_is_written_under_trendknip_home(trendknip_home: Path) -> None:
    config.save(config.load())

    assert paths.config_path() == trendknip_home.resolve() / "config.json"
    assert paths.config_path().exists()


@pytest.mark.parametrize(
    "export", [{"crf": -1}, {"crf": 51}, {"loudness_lufs": 0}, {"loudness_lufs": -70}]
)
def test_impossible_export_settings_are_refused(export: dict[str, float]) -> None:
    with pytest.raises(ValidationError):
        config.ExportSettings(**export)


def test_the_windows_uninstaller_knows_every_key() -> None:
    hooks = Path(__file__).parents[2] / "src-tauri" / "windows" / "hooks.nsh"
    listed = re.findall(r'TRENDKNIP_DELETE_KEY "(.*?)"', hooks.read_text(encoding="utf-8"))
    service = config.KEYRING_SERVICE
    names = (*config.SECRET_NAMES, *config.OLD_SECRET_NAMES)
    assert set(listed) == {service, *(f"{name}@{service}" for name in names)}


@pytest.mark.parametrize(
    ("saved", "expected"),
    [
        # Written down with the first change of any setting, so nobody chose it.
        ({"export": {"pauses": "keep"}}, "long"),
        ({"export": {"pauses": "all"}}, "all"),
        ({"version": 2, "export": {"pauses": "keep"}}, "keep"),
        ({"export": None}, "long"),
        ({}, "long"),
    ],
)
def test_long_pauses_go_unless_the_user_chose(saved: dict[str, object], expected: str) -> None:
    write(json.dumps(saved))
    assert config.load().export.pauses == expected

    # A choice made now stays.
    config.update(lambda s: s.model_copy(update={"export": config.ExportSettings(pauses="keep")}))
    assert config.load().export.pauses == "keep"


@pytest.mark.parametrize(
    ("saved", "shortest"),
    [
        ({"clips": {"min_duration_s": 20.0}}, 8),
        ({"clips": {"min_duration_s": 30.0}}, 30),
        ({"version": 2, "clips": {"min_duration_s": 20.0}}, 20),
    ],
)
def test_the_old_shortest_length_was_not_a_choice(
    saved: dict[str, object], shortest: float
) -> None:
    write(json.dumps(saved))
    assert config.load().clips.min_duration_s == shortest
