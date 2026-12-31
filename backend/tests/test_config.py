"""Settings persistence and secret storage."""

from __future__ import annotations

from pathlib import Path

import pytest

from trendknip import config, paths


def test_defaults_load_without_a_config_file() -> None:
    settings = config.load()

    assert settings.active_provider == "anthropic"
    assert settings.whisper.model == "small"
    assert settings.export.loudness_lufs == -14.0
    assert set(settings.providers) == {"anthropic", "openai", "gemini", "ollama"}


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

    assert settings.active_provider == "anthropic"


def test_load_falls_back_to_defaults_on_invalid_values() -> None:
    paths.ensure_layout()
    paths.config_path().write_text('{"clips": {"max_clips": "many"}}', encoding="utf-8")

    assert config.load().clips.max_clips == 10


def test_provider_returns_active_by_default() -> None:
    settings = config.load()
    settings.active_provider = "gemini"

    assert settings.provider().model == settings.providers["gemini"].model
    assert settings.provider("openai").model == "gpt-4o"


def test_unknown_provider_key_is_created_on_demand() -> None:
    settings = config.load()

    created = settings.provider("some-future-vendor")

    assert created.model == ""
    assert "some-future-vendor" in settings.providers


def test_save_is_atomic_leaving_no_temp_file() -> None:
    config.save(config.load())

    leftovers = list(paths.root().glob("*.tmp"))
    assert leftovers == []


class TestSecrets:
    def test_secret_round_trip_via_keyring(self, fake_keyring) -> None:
        config.set_secret("anthropic", "sk-ant-test")

        assert config.get_secret("anthropic") == "sk-ant-test"

    def test_keyring_storage_never_touches_config_file(self, fake_keyring) -> None:
        config.set_secret("anthropic", "sk-ant-test")
        config.save(config.load())

        raw = paths.config_path().read_text(encoding="utf-8")
        assert "sk-ant-test" not in raw

    def test_missing_secret_returns_none(self, fake_keyring) -> None:
        assert config.get_secret("openai") is None

    def test_delete_removes_the_secret(self, fake_keyring) -> None:
        config.set_secret("openai", "sk-openai-test")
        config.delete_secret("openai")

        assert config.get_secret("openai") is None

    def test_environment_variable_overrides_stored_secret(
        self, fake_keyring, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        config.set_secret("anthropic", "from-keyring")
        monkeypatch.setenv("TRENDKNIP_SECRET_ANTHROPIC", "from-env")

        assert config.get_secret("anthropic") == "from-env"


class TestSecretsWithoutKeyring:
    """No keyring means no storage. Never a quiet fallback to readable text."""

    def test_set_raises_and_writes_nothing(self, no_keyring) -> None:
        with pytest.raises(config.SecretStorageError):
            config.set_secret("anthropic", "sk-plaintext")
        config.save(config.load())
        assert "sk-plaintext" not in paths.config_path().read_text(encoding="utf-8")

    def test_get_returns_none(self, no_keyring) -> None:
        assert config.get_secret("anthropic") is None

    def test_a_broken_keyring_raises_on_write(self, failing_keyring) -> None:
        with pytest.raises(config.SecretStorageError) as caught:
            config.set_secret("gemini", "sk-gemini")
        assert "sk-gemini" not in str(caught.value)

    def test_a_broken_keyring_reads_as_unset(self, failing_keyring) -> None:
        assert config.get_secret("gemini") is None

    def test_unknown_names_are_refused(self, fake_keyring) -> None:
        with pytest.raises(ValueError):
            config.set_secret("aws", "x")


def test_config_file_is_written_under_trendknip_home(trendknip_home: Path) -> None:
    config.save(config.load())

    assert paths.config_path() == trendknip_home.resolve() / "config.json"
    assert paths.config_path().exists()
