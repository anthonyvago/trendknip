"""Filesystem layout for everything TrendKnip writes.

Based on ``paths.py`` from artbyjazi/autoclip (MIT), see THIRD_PARTY_NOTICES.md.

The root follows the platform convention (SPECIFICATION.md, 4.2) and can be
moved with ``TRENDKNIP_HOME``, which is what the tests use.

Layout::

    <root>/
      media/<source_id>/   source videos
      work/<job_id>/       stage intermediates (audio, transcript, crop paths)
      video_styles/<id>/   example pictures of a style, made by the user's own model
      exports/             finished clips, if there is no folder for videos to put them in
      models/              speech and face models, downloaded on demand
      backups/             database copies made before a migration
      logs/                rotating log files
      trendknip.db         SQLite database
      config.json          settings; secrets live in the OS keyring
      speech_trials.json   whether the graphics chip of this Mac is better at speech
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ENV_HOME = "TRENDKNIP_HOME"
APP_DIR_NAME = "TrendKnip"
DB_NAME = "trendknip.db"


def _platform_root() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Roaming") / APP_DIR_NAME
    # Linux is not a supported target, but development and CI run on it.
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / APP_DIR_NAME


def root() -> Path:
    """Return the data directory.

    Resolved on every call rather than cached at import time, so tests that
    patch ``TRENDKNIP_HOME`` take effect without reloading the module.
    """
    override = os.environ.get(ENV_HOME)
    return (Path(override).expanduser() if override else _platform_root()).resolve()


def media_dir() -> Path:
    return root() / "media"


def work_dir() -> Path:
    return root() / "work"


def exports_dir() -> Path:
    return root() / "exports"


def models_dir() -> Path:
    return root() / "models"


def backups_dir() -> Path:
    return root() / "backups"


def logs_dir() -> Path:
    return root() / "logs"


def db_path() -> Path:
    return root() / DB_NAME


def config_path() -> Path:
    return root() / "config.json"


def creations_dir() -> Path:
    """Sound and pictures of videos from a prompt, in a folder per creation."""
    return root() / "creations"


def job_work_dir(job_id: str) -> Path:
    """Return the per-job scratch directory for pipeline stage artifacts."""
    return work_dir() / job_id


def source_media_dir(source_id: str) -> Path:
    """Return the directory holding a source's media."""
    return media_dir() / source_id


def ensure_layout() -> Path:
    """Create the directory tree if absent and return the root."""
    base = root()
    for path in (
        base,
        media_dir(),
        work_dir(),
        exports_dir(),
        models_dir(),
        logs_dir(),
        creations_dir(),
    ):
        path.mkdir(parents=True, exist_ok=True)
    return base


def is_inside(path: Path, parent: Path) -> bool:
    """True when ``path`` resolves to something below ``parent``.

    Resolving first defeats both ``..`` segments and symlinks pointing out.
    """
    return path.resolve().is_relative_to(parent.resolve())
