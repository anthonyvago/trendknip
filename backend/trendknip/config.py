"""Settings persistence and secret storage.

Based on ``config.py`` from artbyjazi/autoclip (MIT), see THIRD_PARTY_NOTICES.md.

Settings live in ``<root>/config.json``. Secrets live only in the OS keyring:
Keychain on macOS, Credential Manager on Windows. Unlike the original code there
is no plaintext fallback (SPECIFICATION.md, 12.3): when the keyring refuses, the
caller gets :class:`SecretStorageError` and the user is told.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import stat
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from . import paths

log = logging.getLogger(__name__)

KEYRING_SERVICE = "TrendKnip"

ProviderName = Literal["anthropic", "openai", "gemini", "ollama"]

#: Providers that authenticate with an API key. Ollama runs locally and needs none.
KEYED_PROVIDERS: tuple[str, ...] = ("anthropic", "openai", "gemini")

#: Every secret the app may store. Anything else is refused.
SECRET_NAMES: tuple[str, ...] = (*KEYED_PROVIDERS,)


class ProviderSettings(BaseModel):
    """Per-provider configuration. The API key itself is never stored here."""

    model: str = ""
    #: Only meaningful for the OpenAI-compatible provider. Pointing this at
    #: OpenRouter, Groq, DeepSeek, or a local LM Studio server is the supported
    #: way to use any other vendor.
    base_url: str | None = None


class WhisperSettings(BaseModel):
    #: tiny | base | small | medium | large-v3 — or a local path.
    model: str = "small"
    #: Force a CTranslate2 compute type. Empty means "let hardware detection pick".
    compute_type: str = ""
    #: ISO 639-1 code, or empty for auto-detection.
    language: str = ""


class ClipSettings(BaseModel):
    min_duration_s: float = 20.0
    max_duration_s: float = 90.0
    max_clips: int = 10


class ExportSettings(BaseModel):
    ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    caption_style: str = "bold_pop"
    #: Integrated loudness target in LUFS. -14 is the de-facto platform standard.
    loudness_lufs: float = -14.0
    #: Use h264_nvenc when the hardware supports it. Falls back to libx264.
    prefer_hardware_encoder: bool = True
    crf: int = 18
    #: Also write a .srt sidecar next to each exported clip.
    write_srt: bool = False


class Settings(BaseModel):
    """Top-level persisted settings."""

    active_provider: ProviderName = "anthropic"
    providers: dict[str, ProviderSettings] = Field(
        default_factory=lambda: {
            "anthropic": ProviderSettings(model="claude-sonnet-5"),
            "openai": ProviderSettings(model="gpt-4o"),
            "gemini": ProviderSettings(model="gemini-2.0-flash"),
            "ollama": ProviderSettings(model="", base_url="http://localhost:11434"),
        }
    )
    whisper: WhisperSettings = Field(default_factory=WhisperSettings)
    clips: ClipSettings = Field(default_factory=ClipSettings)
    export: ExportSettings = Field(default_factory=ExportSettings)

    model_config = {"extra": "ignore"}

    def provider(self, name: str | None = None) -> ProviderSettings:
        """Return settings for ``name``, defaulting to the active provider."""
        key = name or self.active_provider
        return self.providers.setdefault(key, ProviderSettings())


def load() -> Settings:
    """Read settings from disk, falling back to defaults on a missing or bad file."""
    path = paths.config_path()
    if not path.exists():
        return Settings()
    try:
        raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Could not read %s (%s); falling back to defaults.", path, exc)
        return Settings()

    try:
        return Settings.model_validate(raw)
    except ValidationError as exc:
        log.warning("Invalid settings in %s (%s); falling back to defaults.", path, exc)
        return Settings()


def save(settings: Settings) -> None:
    """Write settings to disk atomically, with owner-only permissions."""
    paths.ensure_layout()
    path = paths.config_path()

    payload = settings.model_dump(mode="json")

    # Write to a sibling temp file then replace, so an interrupted write can
    # never leave a truncated config behind.
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    _restrict_permissions(tmp)
    os.replace(tmp, path)


def _restrict_permissions(path: Path) -> None:
    """Best-effort chmod 600. A no-op where the platform doesn't support it."""
    with contextlib.suppress(OSError):  # platform dependent
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)


# --------------------------------------------------------------------------
# Secrets
# --------------------------------------------------------------------------


class SecretStorageError(RuntimeError):
    """The OS keyring could not store, read, or remove a secret."""


def _keyring() -> Any:
    """Return a usable keyring module, or None if no backend works.

    Importing ``keyring`` succeeds even with no backend; the failure only shows
    up on first use, so we probe explicitly.
    """
    try:
        import keyring
        from keyring.backends.fail import Keyring as FailKeyring
    except ImportError:  # pragma: no cover - keyring is a hard dependency
        return None

    try:
        if isinstance(keyring.get_keyring(), FailKeyring):
            return None
    except Exception:  # pragma: no cover - backend probing can raise anything
        return None
    return keyring


def _check_name(name: str) -> None:
    if name not in SECRET_NAMES:
        raise ValueError(f"Unknown secret {name!r}. Expected one of: {', '.join(SECRET_NAMES)}")


def get_secret(name: str) -> str | None:
    """Return a stored secret, or None when it is not set or cannot be read."""
    _check_name(name)
    override = os.environ.get(f"TRENDKNIP_SECRET_{name.upper()}")
    if override:
        return override

    kr = _keyring()
    if kr is None:
        return None
    try:
        return kr.get_password(KEYRING_SERVICE, name) or None
    except Exception as exc:
        log.warning("Keyring read failed for %s: %s", name, type(exc).__name__)
        return None


def set_secret(name: str, value: str) -> None:
    """Store a secret in the OS keyring.

    Raises :class:`SecretStorageError` instead of writing the value anywhere
    else, so a key never ends up on disk as readable text.
    """
    _check_name(name)
    kr = _keyring()
    if kr is None:
        raise SecretStorageError("No OS keyring is available on this computer.")
    try:
        kr.set_password(KEYRING_SERVICE, name, value)
    except Exception as exc:
        raise SecretStorageError(f"The OS keyring refused the key ({type(exc).__name__}).") from exc


def delete_secret(name: str) -> None:
    """Remove a secret. Removing one that is not set is not an error."""
    _check_name(name)
    kr = _keyring()
    if kr is None:
        return
    with contextlib.suppress(Exception):
        kr.delete_password(KEYRING_SERVICE, name)
