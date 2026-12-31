"""The log never names a video, even when code logs more than it should."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path

import pytest

from trendknip.errors import JobError
from trendknip.logs import RedactingFormatter

TITLE = "Mijn geheime clip.mp4 deel 2"


def written(message: str, *args: object, error: BaseException | None = None) -> str:
    record = logging.LogRecord("x", logging.ERROR, "x.py", 1, message, args, None)
    if error is not None:
        record.exc_info = (type(error), error, error.__traceback__)
        record.exc_text = f"already formatted: {error}"
    return RedactingFormatter("%(levelname)s %(message)s").format(record)


def failed(work: Callable[[], None]) -> BaseException:
    try:
        work()
    except Exception as exc:
        return exc
    raise AssertionError


@pytest.mark.parametrize(
    "path",
    [
        f"/Users/jan/Videos/{TITLE}.mp4",
        f"~/Videos/{TITLE}.srt",
        rf"C:\Users\Jan\{TITLE}.mp4",
        rf"\\nas\clips\{TITLE}",
        f"/Volumes/USB/{TITLE}",
    ],
)
def test_paths(path: str) -> None:
    for text in (f"Cannot write '{path}'", f"Cannot write: {path}", f"{path}: denied"):
        assert "geheime" not in written(text)
        assert "deel 2" not in written(text)
        assert "[path]" in written("%s", text)


def test_the_reason_after_a_media_file_stays() -> None:
    text = written("/data/media/12ab/source.mp4: Invalid data found")

    assert text == "ERROR [path]: Invalid data found"


@pytest.mark.parametrize(
    "text",
    ["Unexpected error in GET /api/jobs/12ab.", "Done with 1/2, see https://example.com/x"],
)
def test_ordinary_text_stays(text: str) -> None:
    assert written(text) == f"ERROR {text}"


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (OSError(13, "Permission denied", TITLE), "PermissionError: errno 13"),
        (ValueError(TITLE), "ValueError"),
        (JobError("no_clips", "No part qualifies."), "JobError: No part qualifies."),
        (sqlite3.OperationalError("database is locked"), "OperationalError: database is locked"),
    ],
)
def test_an_error_as_part_of_a_message(error: Exception, shown: str) -> None:
    assert written("Failed: %s", error) == f"ERROR Failed: {shown}"


def test_a_traceback_has_places_but_no_messages(tmp_path: Path) -> None:
    def work() -> None:
        try:
            (tmp_path / TITLE).read_text()
        except OSError as exc:
            raise ValueError(f"cannot read {TITLE}") from exc

    text = written("It failed.", error=failed(work))

    assert "geheime" not in text
    assert "FileNotFoundError: errno 2" in text
    assert text.endswith("ValueError")
    assert 'test_logs.py", line' in text
