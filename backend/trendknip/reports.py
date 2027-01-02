"""The error report: a text file the user reads first and then decides to send.

It holds no keys, transcripts, titles, names of videos, or folders of the user
(SPECIFICATION.md, 13.3). Two rules make that hold when other code changes:
settings and log lines are left out unless they are known to be harmless, and a
log line with something private in it is dropped rather than patched.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections import deque
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path, PurePosixPath
from typing import Any, get_args

from . import __version__, config, db, logs, paths, system
from .customise import styles, themes

LOG_LINES = 200
MAX_LINE = 300
SUFFIX = ".txt"

PACKAGES = ("faster-whisper", "ctranslate2", "onnxruntime", "yt-dlp")

# -- Settings ----------------------------------------------------------------

#: Text settings that are a choice from a list or an ID of the app. All other text
#: is the user's own, such as folders and addresses.
CHOICES = frozenset(
    {
        "active_provider",
        *("general.language", "whisper.model", "whisper.compute_type", "whisper.language"),
        *(
            "export.ratio",
            "export.caption_style",
            "branding.logo_corner",
            "discover.region",
            "publish.postiz_mode",
        ),
        *("appearance.theme", "appearance.light_theme", "appearance.dark_theme"),
        "updates.channel",
        *(f"providers.{name}.model" for name in get_args(config.ProviderName)),
    }
)
#: A model can also be a folder on this computer, so even a choice has to look like one.
_PLAIN = re.compile(r"[\w.:\-]{0,60}")


def _settings_lines(value: Any, name: str = "") -> list[str]:
    if isinstance(value, dict):
        return [
            line
            for key, item in value.items()
            for line in _settings_lines(item, f"{name}.{key}" if name else str(key))
        ]
    if isinstance(value, list):
        value = f"{len(value)} item(s)"
    elif isinstance(value, str) and not (name in CHOICES and _PLAIN.fullmatch(value)):
        value = "[filled in]" if value else ""
    return [f"{name}: {'[empty]' if value == '' else value}"]


# -- What is private ---------------------------------------------------------

#: Columns with text from or about videos, in whatever tables this version has.
PRIVATE_COLUMNS = frozenset(
    {
        *(
            "title",
            "titles_json",
            "hook",
            "opening_text",
            "description",
            "hashtags_json",
            "reason",
            "filename",
            "label",
            "note",
            "attribution",
            "content",
        ),
        *("channel", "channel_title", "channel_name", "clip_title"),
        # Of a video that was made from a text, and of its style.
        *("prompt", "idea", "look", "name"),
    }
)
#: This many words in a row from a transcript are a quote, not a coincidence.
QUOTE_WORDS = 4


def _private_texts() -> set[str]:
    """Titles, names, and other text of the user, in lower case."""
    texts = {item["name"] for folder in (themes, styles) for item in folder.all()}
    clips = config.load().clips
    texts |= {clips.extra_instructions, clips.channel_topic}
    with db.connection() as conn:
        tables = [
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        ]
        for table in tables:
            columns = {row["name"] for row in conn.execute(f'PRAGMA table_info("{table}")')}
            for column in columns & PRIVATE_COLUMNS:
                # The names come from the database itself, not from a user.
                query = f'SELECT DISTINCT "{column}" FROM "{table}"'  # noqa: S608
                found = [row[0] for row in conn.execute(query) if isinstance(row[0], str)]
                if column.endswith("_json"):  # a list of texts
                    found = [text for value in found for text in json.loads(value)]
                texts.update(found)
    return {text.strip().lower() for text in texts if len(text.strip()) > 1}


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _quotes(words: list[str]) -> set[tuple[str, ...]]:
    return {tuple(words[i : i + QUOTE_WORDS]) for i in range(len(words) - QUOTE_WORDS + 1)}


def _transcripts() -> list[list[str]]:
    with db.connection() as conn:
        rows = conn.execute("SELECT json_path FROM transcripts").fetchall()
    found = []
    for (path,) in rows:
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            words = json.loads(Path(path).read_text(encoding="utf-8"))["words"]
            found.append(_words(" ".join(word["text"] for word in words)))
    return found


# -- Log lines ---------------------------------------------------------------

_ENTRY = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} [A-Z]+ [\w.]+): (.*)")
_FRAME = re.compile(r'\s+File "(.+)", line (\d+), in (\S+)')
_EXCEPTION = re.compile(
    r"((?:\w+\.)*\w*(?:Error|Exception|Exit|Interrupt|Cancelled|Failed))(?::.*)?"
)
_TRACEBACK_TEXT = (
    "Traceback (most recent call last):",
    "During handling of the above exception, another exception occurred:",
    "The above exception was the direct cause of the following exception:",
)

_PATH = re.compile(r"(?:^|[\s\"'(=:])(?:~[\\/]|/\w|file:|[A-Za-z]:[\\/]|\\\\)")
_MEDIA_FILE = re.compile(
    r"\.(?:mp4|mov|mkv|webm|m4v|avi|mp3|wav|m4a|aac|flac|ogg|opus|srt|ass|vtt)\b", re.IGNORECASE
)
#: What yt-dlp says about a video can name the video or its maker.
_YTDLP = re.compile(r"\[youtube[\w:]*\]|\b(?:Extractor|Download)Error\b|yt-dlp stopped with \w+:")
_URL = re.compile(r"\w+://\S+")
_EMAIL = re.compile(r"\S+@\S+\.\w+")
#: Text between quotes, or between brackets unless it is an amount or an error name.
_ENCLOSED = re.compile(
    r"'[^']*'|\"[^\"]*\"|“[^”]*”|\((?!~?[\d.,]+ ?(?:%|\w{1,2})?\)|\w+Error\))[^()]*\)"
)


class LogCleaner:
    def __init__(self) -> None:
        self._secrets = config.secret_values()
        self._private = _private_texts()
        self._data_root = str(paths.root())
        self._quoted: set[tuple[str, ...]] = set()

    def clean(self, lines: list[str]) -> list[str]:
        self._quoted = self._find_quotes(lines)
        return [cleaned for line in lines if (cleaned := self._line(line)) is not None]

    def without_secrets(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "[redacted]")
        return logs.redact(text)

    @staticmethod
    def _find_quotes(lines: list[str]) -> set[tuple[str, ...]]:
        """Word sequences that appear both in the log and in a transcript."""
        candidates: set[tuple[str, ...]] = set()
        for line in lines:
            candidates |= _quotes(_words(line))
        return {quote for words in _transcripts() for quote in _quotes(words) & candidates}

    def _line(self, line: str) -> str | None:
        """The line without private parts, or None when it does not belong in a report."""
        if entry := _ENTRY.fullmatch(line):
            return f"{entry[1]}: {self._message(entry[2])}"
        # Anything else belongs to the entry before it. Only the shape of a
        # traceback is useful; output of FFmpeg, for example, names the video.
        if frame := _FRAME.fullmatch(line):
            return f"  {_module_path(frame[1])}:{frame[2]} in {frame[3]}"
        if line in _TRACEBACK_TEXT:
            return line
        if error := _EXCEPTION.fullmatch(line):
            return error[1]
        return None

    def _message(self, message: str) -> str:
        message = message.replace(self._data_root, "[data]")
        lowered = message.lower()
        if (
            _MEDIA_FILE.search(message)
            or _PATH.search(message)
            or _YTDLP.search(message)
            or any(_mentions(lowered, text) for text in self._private)
            or _quotes(_words(message)) & self._quoted
        ):
            return "[left out: may name a video or a folder]"
        message = self.without_secrets(message)
        for pattern, replacement in (
            (_URL, "[address]"),
            (_EMAIL, "[email]"),
            (_ENCLOSED, "[text]"),
        ):
            message = pattern.sub(replacement, message)
        return message if len(message) <= MAX_LINE else f"{message[:MAX_LINE]}…"


def _mentions(lowered: str, text: str) -> bool:
    return text in lowered and bool(re.search(rf"(?<!\w){re.escape(text)}(?!\w)", lowered))


def _module_path(path: str) -> str:
    """Where a source file is within its package, without the folder of the installation."""
    parts = PurePosixPath(path.replace("\\", "/")).parts
    for marker in ("site-packages", "trendknip"):
        if marker in parts:
            last = len(parts) - 1 - parts[::-1].index(marker)
            return "/".join(parts[last + (marker == "site-packages") :])
    return parts[-1] if parts else ""


def _recent_log_lines() -> list[str]:
    lines: deque[str] = deque(maxlen=LOG_LINES)
    # The previous file too: the log may have moved on just after the error.
    for name in (f"{logs.LOG_NAME}.1", logs.LOG_NAME):
        with contextlib.suppress(OSError):
            lines.extend((paths.logs_dir() / name).read_text("utf-8", "replace").splitlines())
    return list(lines)


# -- The report --------------------------------------------------------------


def _version_lines() -> list[str]:
    lines = [f"TrendKnip: {__version__}"]
    for package in PACKAGES:
        with contextlib.suppress(metadata.PackageNotFoundError):
            lines.append(f"{package}: {metadata.version(package)}")
    return lines


def _system_lines() -> list[str]:
    found = system.report()
    return [
        f"System: {found.platform}",
        f"Python: {found.python_version}",
        f"FFmpeg: {found.ffmpeg.version or 'not found'}",
        f"Captions (libass): {found.ffmpeg.has_libass}",
        f"NVIDIA encoder works: {found.ffmpeg.nvenc_works}",
        f"Processing: {found.gpu.accel}, {found.gpu.name or 'no supported graphics card'}",
        f"Compute type: {found.gpu.compute_type}",
    ]


def _job_lines() -> list[str]:
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT created_at, status, current_stage, error_code FROM jobs"
            " ORDER BY created_at DESC LIMIT 10"
        )
        return [" ".join(value for value in row if value) for row in rows]


def build() -> str:
    cleaner = LogCleaner()
    settings = config.load().model_dump(mode="json")
    keys = [f"key {name}: {config.secret_origin(name) is not None}" for name in config.SECRET_NAMES]
    sections = {
        "Versions": _version_lines(),
        "System": _system_lines(),
        "Settings": _settings_lines(settings) + keys,
        "Latest analyses": _job_lines() or ["none"],
        "Latest log lines": cleaner.clean(_recent_log_lines()) or ["none"],
    }
    text = (
        f"TrendKnip error report, {datetime.now(UTC):%Y-%m-%d %H:%M} UTC\n"
        "Keys, transcripts, titles, file names, and folders are left out.\n"
        "Read it before you share it.\n"
    )
    for title, lines in sections.items():
        text += f"\n{title}\n{'-' * len(title)}\n" + "".join(f"{line}\n" for line in lines)
    return cleaner.without_secrets(text)
