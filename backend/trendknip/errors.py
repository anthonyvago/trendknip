"""Failures that end a job, with a stable code the interface translates."""

from __future__ import annotations

import errno
import sqlite3


class JobError(RuntimeError):
    """A job cannot continue. ``code`` is one of the job error codes in docs/API.md.

    The message is English and ends up in the log and the database, so it must
    never contain transcript text, titles, or keys.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class JobCancelled(RuntimeError):
    """The work was stopped on request: by the user, or because the app closes."""


def is_disk_full(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.Error):
        # The low byte is the kind of error. On a full disk SQLite gives either.
        kind = getattr(exc, "sqlite_errorcode", 0) & 0xFF
        return kind in (sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR)
    if isinstance(exc, OSError):
        windows_disk_full = getattr(exc, "winerror", None) in (39, 112)
        return exc.errno in (errno.ENOSPC, errno.EDQUOT) or windows_disk_full
    return False
