"""Failures that end a job, with a stable code the interface translates."""

from __future__ import annotations

import errno
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Space:
    """The numbers that go with a full disk, so the user knows how much to free up."""

    #: With what the app always leaves free.
    needed_bytes: int
    free_bytes: int


class JobError(RuntimeError):
    """A job cannot continue. ``code`` is one of the job error codes in docs/API.md.

    The message is English and ends up in the log and the database, so it must
    never contain transcript text, titles, or keys.
    """

    def __init__(self, code: str, message: str, space: Space | None = None) -> None:
        super().__init__(message)
        self.code = code
        #: Only with ``disk_full``.
        self.space = space


class JobCancelled(RuntimeError):
    """The work was stopped on request: by the user, or because the app closes."""


def describe(exc: BaseException) -> str:
    """An error for the log, without text that can hold a title, path, or transcript."""
    name = type(exc).__name__
    if isinstance(exc, JobError | sqlite3.Error):
        return f"{name}: {exc}"
    if isinstance(exc, OSError) and exc.errno is not None:
        return f"{name}: errno {exc.errno}"
    code = getattr(exc, "code", None)
    return f"{name}: {code}" if isinstance(code, str) else name


def is_locked(exc: Exception) -> bool:
    """Whether something else is writing to the database, so a second try can work."""
    kind = getattr(exc, "sqlite_errorcode", 0) & 0xFF
    return kind in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def is_disk_full(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.Error):
        # The low byte is the kind of error. On a full disk SQLite gives either.
        kind = getattr(exc, "sqlite_errorcode", 0) & 0xFF
        return kind in (sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR)
    if isinstance(exc, OSError):
        windows_disk_full = getattr(exc, "winerror", None) in (39, 112)
        return exc.errno in (errno.ENOSPC, errno.EDQUOT) or windows_disk_full
    return False
