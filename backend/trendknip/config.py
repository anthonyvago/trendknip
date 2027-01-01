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
import re
import stat
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from . import files, paths, videos_folder
from .addresses import AddressError, origin, with_scheme
from .errors import describe

log = logging.getLogger(__name__)

KEYRING_SERVICE = "TrendKnip"

#: "quick" selects highlights without AI (SPECIFICATION.md, 7.4).
ProviderName = Literal["quick", "gemini", "ollama"]

#: Providers that authenticate with an API key. Ollama runs locally and needs none.
KEYED_PROVIDERS: tuple[str, ...] = ("gemini",)

AI_PROVIDERS: tuple[str, ...] = (*KEYED_PROVIDERS, "ollama")

#: Every secret the app may store. Anything else is refused.
SECRET_NAMES: tuple[str, ...] = (
    *KEYED_PROVIDERS,
    *("youtube_api_key", "postiz_api_key", "pexels_api_key", "pixabay_api_key"),
)

#: Of services that the app used before. Nothing reads what is in them: the user can see that
#: they are there, and remove them.
OLD_SECRET_NAMES: tuple[str, ...] = ("anthropic", "openai", "elevenlabs_api_key")

#: The models of Gemini that Google offers on its free tier, for text and for pictures as a
#: question, the best first. https://aistudio.google.com/docs/pricing, read on 1 January 2027.
#: The app uses no other model, because that could lead to a bill.
FREE_GEMINI_MODELS: tuple[str, ...] = (
    *("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3-flash-preview"),
    *("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"),
)


#: Where each service is, unless the user fills in another address.
DEFAULT_ADDRESSES: dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com",
    "ollama": "http://localhost:11434",
    "youtube_api_key": "https://youtube.googleapis.com/youtube/v3",
    "pexels_api_key": "https://api.pexels.com",
    "pixabay_api_key": "https://pixabay.com",
}


class ProviderSettings(BaseModel):
    """Per-provider configuration. The API key itself is never stored here."""

    model: str = ""
    #: Where Ollama is, when that is another computer.
    base_url: str | None = None


class WhisperSettings(BaseModel):
    #: ID of a speech model, see SPEECH_MODELS in models.py.
    model: str = "small"
    #: Force a CTranslate2 compute type. Empty means "let hardware detection pick".
    compute_type: str = ""
    #: ISO 639-1 code, or empty for auto-detection.
    language: str = ""
    #: Use an NVIDIA card when there is one.
    use_gpu: bool = True
    #: Let the graphics chip of a Mac do it where a trial shows that is better. Off, because
    #: that part of CTranslate2 is experimental and stops with an error now and then.
    use_apple_gpu: bool = False


class ClipSettings(BaseModel):
    #: Short enough for one sentence that lands. A clip is never made longer than its point.
    min_duration_s: float = 8.0
    max_duration_s: float = 90.0
    max_clips: int = Field(default=10, ge=1, le=50)
    #: Extra wishes for the AI, such as "mostly funny moments".
    extra_instructions: str = Field(default="", max_length=1000)
    #: What the channel of the user is about, as context for choosing moments.
    channel_topic: str = Field(default="", max_length=200)


class ExportSettings(BaseModel):
    ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    caption_style: str = "bold_pop"
    #: Which pauses new clips lose: none, those above a second, or all.
    pauses: Literal["keep", "long", "all"] = "long"
    #: Integrated loudness target in LUFS. -14 is the de-facto platform standard.
    loudness_lufs: float = Field(default=-14.0, ge=-30, le=-8)
    #: Use h264_nvenc when the hardware supports it. Falls back to libx264.
    prefer_hardware_encoder: bool = True
    #: Quality of the picture for libx264. Lower is better and larger.
    crf: int = Field(default=18, ge=12, le=32)
    #: Also write a .srt sidecar next to each exported clip.
    write_srt: bool = False
    #: Folder for finished clips. None means the default one, see ``export_folder``.
    directory: str | None = None
    #: "videos": a folder between the videos of the user. "app": the hidden data folder of
    #: the app, as before version 0.1.2. "ask": the same, but the user can still be asked.
    default_folder: Literal["videos", "app", "ask"] = "videos"
    #: Placeholders: {title}, {rank}, {ratio}, {date}, {project}.
    filename_pattern: str = Field(default="{title}_{ratio}", min_length=1, max_length=200)


class GeneralSettings(BaseModel):
    #: None follows the language of the system.
    language: Literal["nl", "en"] | None = None
    terms_accepted_at: str | None = None
    onboarding_done: bool = False
    #: Servers for which the user saw that transcript text goes there, as
    #: :func:`trendknip.addresses.origin` writes them.
    ai_notice_accepted: list[str] = Field(default_factory=list)
    #: The same for pictures: who agreed to text did not agree to those.
    ai_pictures_accepted: list[str] = Field(default_factory=list)
    run_in_background: bool = False


class LogoFile(BaseModel):
    """The copy that ``trendknip.logo`` keeps. Only that module changes it."""

    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    width: int = Field(ge=1)
    height: int = Field(ge=1)


class BrandingSettings(BaseModel):
    logo: LogoFile | None = None
    #: For clips where the user did not choose.
    logo_default: bool = True
    #: Longest side, and distance to the free area, as fractions of the short side of the clip.
    logo_size: float = Field(default=0.18, ge=0.05, le=0.5)
    logo_margin: float = Field(default=0.02, ge=0, le=0.15)
    logo_corner: Literal["top-left", "top-right", "bottom-left", "bottom-right"] = "top-left"
    logo_opacity: float = Field(default=0.9, ge=0.1, le=1)


class DiscoverSettings(BaseModel):
    region: str = Field(default="NL", pattern=r"^[A-Z]{2}$")
    interval_hours: Literal[2, 3, 4, 6] = 3
    hide_live: bool = True
    hide_shorter_than_s: int = Field(default=180, ge=0)


class ImportSettings(BaseModel):
    #: The yt-dlp module is off until the user turns it on (SPECIFICATION.md, 7.2).
    youtube_enabled: bool = False
    youtube_consent_at: str | None = None
    #: Days after the last export. None keeps source files.
    delete_sources_after_days: int | None = Field(default=14, ge=1, le=3650)


class PublishSettings(BaseModel):
    postiz_url: str = ""


class AppearanceSettings(BaseModel):
    follow_system: bool = True
    #: Used when follow_system is off.
    theme: str = "montage"
    light_theme: str = "daylight"
    dark_theme: str = "montage"


class CreateVoices(BaseModel):
    en: str | None = None
    nl: str | None = None


class CreateSettings(BaseModel):
    """What a new video from a prompt uses when the user chooses nothing else."""

    #: Ids of voices per language. None is the first one there is.
    voices: CreateVoices = Field(default_factory=CreateVoices)
    speed: float = Field(default=1.0, ge=0.8, le=1.3)
    #: How many voices to choose from, and those that go first.
    voice_count: int = Field(default=10, ge=1, le=100)
    favourite_voices: list[str] = Field(default_factory=list, max_length=100)
    #: The user reads the stories out.
    own_voice: bool = False
    #: Sources of pictures, the most wanted first.
    pictures: list[str] = Field(default_factory=lambda: ["drawn"], max_length=10)
    sound: Literal["none", "soft"] = "none"


class UpdateSettings(BaseModel):
    auto_check: bool = True
    auto_download: bool = False
    channel: Literal["stable", "beta"] = "stable"


#: 2: long pauses are removed by default, and clips may be shorter than 20 seconds.
VERSION = 2


class Settings(BaseModel):
    """Top-level persisted settings."""

    #: Raised when a default changes that older versions wrote down as if it was chosen.
    version: int = VERSION
    general: GeneralSettings = Field(default_factory=GeneralSettings)
    active_provider: ProviderName = "quick"
    providers: dict[str, ProviderSettings] = Field(
        default_factory=lambda: {
            "gemini": ProviderSettings(),
            "ollama": ProviderSettings(base_url=DEFAULT_ADDRESSES["ollama"]),
        }
    )
    whisper: WhisperSettings = Field(default_factory=WhisperSettings)
    clips: ClipSettings = Field(default_factory=ClipSettings)
    export: ExportSettings = Field(default_factory=ExportSettings)
    branding: BrandingSettings = Field(default_factory=BrandingSettings)
    discover: DiscoverSettings = Field(default_factory=DiscoverSettings)
    imports: ImportSettings = Field(default_factory=ImportSettings)
    publish: PublishSettings = Field(default_factory=PublishSettings)
    appearance: AppearanceSettings = Field(default_factory=AppearanceSettings)
    updates: UpdateSettings = Field(default_factory=UpdateSettings)
    create: CreateSettings = Field(default_factory=CreateSettings)

    model_config = {"extra": "ignore"}

    def provider(self, name: str | None = None) -> ProviderSettings:
        """Return settings for ``name``, defaulting to the active provider."""
        key = name or self.active_provider
        return self.providers.setdefault(key, ProviderSettings())

    @model_validator(mode="after")
    def _name_receivers(self) -> Settings:
        """Older versions stored the name of the provider the user agreed to.

        That counts for the address in the same settings. It is saved as a server from
        then on, so a later address is not covered.
        """
        accepted = [
            self.receiver(entry) if entry in AI_PROVIDERS else entry
            for entry in self.general.ai_notice_accepted
        ]
        self.general.ai_notice_accepted = [server for server in accepted if server]
        return self

    def receiver(self, provider: str) -> str | None:
        """The server that gets the text of a video, or None without a usable address."""
        try:
            return origin(self.address_for(provider) or "")
        except AddressError:
            return None

    def address_for(self, secret: str) -> str | None:
        """Where a key or a text goes with these settings.

        ``secret`` is the name of a key or of an AI provider. None when the address is
        not filled in yet.
        """
        if secret == "postiz_api_key":  # noqa: S105
            url = self.publish.postiz_url.strip()
            return with_scheme(url) if url else None
        custom = self.provider(secret).base_url if secret in AI_PROVIDERS else None
        return custom or DEFAULT_ADDRESSES[secret]


#: One thread at a time reads, changes, and writes the file. Reentrant, because a
#: change is a read and a write.
_file_lock = threading.RLock()


def load() -> Settings:
    """Read the settings, or the defaults when there are none yet.

    Values that do not fit are dropped one by one, for example after going back to
    an older version of the app. The original file is kept as ``config.json.bad``.
    Raises ``OSError`` when the file is there but cannot be read: answering with
    defaults would make the next change wipe everything.
    """
    path = paths.config_path()
    with _file_lock:
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            return Settings()

        settings, problems = _parse(content)
        if problems:
            log.warning("Dropped from %s: %s.", path.name, ", ".join(problems))
            try:
                path.with_name(f"{path.name}.bad").write_bytes(content)
                save(settings)
            except OSError as exc:
                # The file is still as it was, so the next read tries again.
                log.warning("Could not repair %s: %s", path.name, describe(exc))
        return settings


def _parse(content: bytes) -> tuple[Settings, list[str]]:
    """The usable settings in a file, and the places that were not usable."""
    try:
        raw = json.loads(content)
    except ValueError:
        return Settings(), ["everything"]

    _forget_old_defaults(raw)
    _forget_old_services(raw)
    _keep_old_folder(raw)
    problems: list[str] = []
    while True:
        try:
            return Settings.model_validate(raw), problems
        except ValidationError as exc:
            # One at a time: removing an item from a list moves the others.
            place = exc.errors()[0]["loc"]
        if not _remove(raw, place):
            return Settings(), ["everything"]
        problems.append(".".join(str(part) for part in place))


def _forget_old_defaults(raw: Any) -> None:
    """Drop what an older version saved as a default, so the new default counts.

    Every setting is saved with the first change of any, so "keep" and 20 seconds say nothing
    about the wish of the user. "long" and "all" were chosen, and stay.
    """
    if not isinstance(raw, dict) or raw.get("version", 1) != 1:
        return
    raw.pop("version", None)
    export = raw.get("export")
    if isinstance(export, dict) and export.get("pauses") == "keep":
        del export["pauses"]
    clips = raw.get("clips")
    if isinstance(clips, dict) and clips.get("min_duration_s") == 20:
        del clips["min_duration_s"]


def _forget_old_services(raw: Any) -> None:
    """A choice for a service that the app no longer uses becomes the free one."""
    if not isinstance(raw, dict):
        return
    if raw.get("active_provider") in ("anthropic", "openai"):
        raw["active_provider"] = "quick"
    providers = raw.get("providers")
    if isinstance(providers, dict):
        for name in ("anthropic", "openai"):
            providers.pop(name, None)
        gemini = providers.get("gemini")
        if isinstance(gemini, dict) and gemini.get("model") not in (*FREE_GEMINI_MODELS, "", None):
            gemini["model"] = FREE_GEMINI_MODELS[0]
    publish = raw.get("publish")
    if isinstance(publish, dict) and publish.pop("postiz_mode", None) == "cloud":
        # It was not in use, and the key that is stored is not for this address.
        publish.pop("postiz_url", None)
    create = raw.get("create")
    if not isinstance(create, dict):
        return
    create.pop("image_service", None)
    chosen = create.get("voices")
    if isinstance(chosen, dict):
        for language, voice in chosen.items():
            if isinstance(voice, str) and OLD_VOICE.match(voice):
                chosen[language] = None
    favourites = create.get("favourite_voices")
    if isinstance(favourites, list):
        create["favourite_voices"] = [v for v in favourites if not OLD_VOICE.match(str(v))]
    pictures = create.get("pictures")
    if isinstance(pictures, list) and {"ai_image", "ai_video"} & set(map(str, pictures)):
        # Whoever wanted pictures that look real gets the free ones, or the question for a key.
        kept = [name for name in pictures if name not in ("ai_image", "ai_video")]
        create["pictures"] = kept if set(kept) - {"drawn"} else ["pixabay", *kept]


#: A service that is gone, and voices that Google made from a description.
OLD_VOICE = re.compile(r"elevenlabs:|gemini:(?:voices/)?voice_")


def _keep_old_folder(raw: Any) -> None:
    """Whoever used a version before 0.1.2 finds new clips where the earlier ones are."""
    if isinstance(raw, dict):
        export = raw.setdefault("export", {})
        if isinstance(export, dict):
            export.setdefault("default_folder", "ask")


def videos_export_folder() -> Path | None:
    """The folder for clips between the videos of the user, if there is one."""
    videos = videos_folder.find()
    return videos / paths.APP_DIR_NAME if videos else None


def export_folder(settings: ExportSettings) -> Path:
    """Where finished clips go. Not always there yet."""
    if settings.directory:
        return Path(settings.directory)
    if settings.default_folder == "videos" and (folder := videos_export_folder()):
        return folder
    return paths.exports_dir()


def suggested_export_folder(settings: ExportSettings) -> Path | None:
    """A better place than the hidden folder, to offer once."""
    if settings.directory or settings.default_folder != "ask":
        return None
    return videos_export_folder()


def _remove(raw: Any, place: tuple[int | str, ...]) -> bool:
    """Remove the innermost part of ``place`` that exists in ``raw``."""
    container, key = None, None
    for part in place:
        inside = isinstance(raw, dict) and part in raw
        inside = inside or (isinstance(raw, list) and isinstance(part, int) and part < len(raw))
        if not inside:
            break
        container, key = raw, part
        raw = raw[part]
    if container is None:
        return False
    del container[key]
    return True


def save(settings: Settings) -> None:
    """Write settings to disk atomically, with owner-only permissions."""
    with _file_lock, files.atomic_path(paths.config_path()) as temporary:
        temporary.write_text(json.dumps(settings.model_dump(mode="json"), indent=2), "utf-8")
        _restrict_permissions(temporary)


def update(change: Callable[[Settings], Settings]) -> Settings:
    """Change the settings without losing a change that is made at the same time."""
    with _file_lock:
        settings = change(load())
        save(settings)
        return settings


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


#: Nothing is ever sent here. For an old key whose address cannot be understood.
_NOWHERE = "https://unknown.invalid"


def get_secret(name: str, address: str | None = None) -> str | None:
    """The key for ``address``, or for the service itself when there is no address.

    A key belongs to the server it was entered for (:func:`trendknip.addresses.origin`).
    For any other server the answer is None, as it is when there is no key or the
    keyring cannot be read.
    """
    found = _stored(name)
    try:
        server = origin(address or DEFAULT_ADDRESSES.get(name, ""))
    except AddressError:
        return None
    return found[1] if found and found[0] == server else None


def secret_origin(name: str) -> str | None:
    """The server a stored key belongs to, whatever the settings say now."""
    found = _stored(name)
    return found[0] if found else None


def secret_values() -> list[str]:
    """Every stored key, for removing them from a text."""
    old = [value.rpartition(" ")[2] for value in _old_secrets().values()]
    return [found[1] for name in SECRET_NAMES if (found := _stored(name))] + old


#: Before, the key of Postiz could be for the service of Postiz itself.
_OLD_POSTIZ = ("https://api.postiz.com ", f"{_NOWHERE} ")


def old_secrets() -> list[str]:
    """The names of the keys that are stored and that the app no longer uses."""
    return list(_old_secrets())


def _old_secrets() -> dict[str, str]:
    kr = _keyring()
    if kr is None:
        return {}
    found = {}
    for name in (*OLD_SECRET_NAMES, "postiz_api_key"):
        try:
            value = _read_keyring(kr, name)
        except SecretStorageError as exc:
            log.warning("%s: %s", name, exc)
            continue
        # That of an own server is still used.
        if value and (name in OLD_SECRET_NAMES or value.startswith(_OLD_POSTIZ)):
            found[name] = value
    return found


def _stored(name: str) -> tuple[str, str] | None:
    """The server and the key."""
    _check_name(name)
    # For development. Without a server in front it is for the service itself.
    if override := os.environ.get(f"TRENDKNIP_SECRET_{name.upper()}"):
        server = DEFAULT_ADDRESSES.get(name) or load().address_for(name) or _NOWHERE
        return _unpack(override) or (origin(server), override)
    try:
        return bind_secret(name)
    except SecretStorageError as exc:
        log.warning("%s: %s", name, exc)
        return None


def bind_secret(name: str) -> tuple[str, str] | None:
    """Make sure a stored key says which server it is for, and return both.

    Older versions stored only the key. It then belongs to the address in the settings,
    so this has to happen before that address changes.
    """
    kr = _keyring()
    raw = _read_keyring(kr, name) if kr is not None else None
    if not raw:
        return None
    if found := _unpack(raw):
        return found
    with _file_lock:  # so the address cannot change in between
        address = load().address_for(name) or DEFAULT_ADDRESSES.get(name, "")
        try:
            server = origin(address)
        except AddressError:
            server = _NOWHERE
        _write_keyring(kr, name, server, raw)
    log.info("The key for %s now belongs to its server only.", name)
    return server, raw


def set_secret(name: str, value: str, address: str | None = None) -> None:
    """Store a key for the server at ``address``, or for the service itself.

    Raises :class:`SecretStorageError` instead of writing the value anywhere
    else, so a key never ends up on disk as readable text.
    """
    _check_name(name)
    kr = _keyring()
    if kr is None:
        raise SecretStorageError("No OS keyring is available on this computer.")
    _write_keyring(kr, name, origin(address or DEFAULT_ADDRESSES.get(name, "")), value)


def delete_secret(name: str) -> None:
    """Remove a key. Removing one that is not there is not an error.

    Raises :class:`SecretStorageError` when the key may still be there.
    """
    if name not in OLD_SECRET_NAMES:
        _check_name(name)
    kr = _keyring()
    if kr is None:
        raise SecretStorageError("No OS keyring is available on this computer.")
    # Asked first, because keyrings report "not found" and "locked" the same way.
    if _read_keyring(kr, name) is None:
        return
    try:
        kr.delete_password(KEYRING_SERVICE, name)
    except Exception as exc:
        raise SecretStorageError(
            f"The OS keyring did not remove the key ({type(exc).__name__})."
        ) from exc


def _unpack(stored: str) -> tuple[str, str] | None:
    """Server and key are one value, so they can never get out of step."""
    server, _, key = stored.partition(" ")
    return (server, key) if key and server.startswith(("https://", "http://")) else None


def _read_keyring(kr: Any, name: str) -> str | None:
    try:
        value: str | None = kr.get_password(KEYRING_SERVICE, name)
        return value
    except Exception as exc:
        raise SecretStorageError(f"The OS keyring cannot be read ({type(exc).__name__}).") from exc


def _write_keyring(kr: Any, name: str, server: str, key: str) -> None:
    try:
        kr.set_password(KEYRING_SERVICE, name, f"{server} {key}")
    except Exception as exc:
        raise SecretStorageError(f"The OS keyring refused the key ({type(exc).__name__}).") from exc
