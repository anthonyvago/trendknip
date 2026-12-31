"""Links the user pasted, and what yt-dlp told about them."""

from __future__ import annotations

from dataclasses import astuple, dataclass, field
from datetime import datetime, timedelta

from . import connection
from .models import new_id, utcnow

#: A link that did not become a project.
UNUSED = timedelta(days=1)
#: Details of a project, for as long as we keep those of YouTube (6.3).
MAX_AGE = timedelta(days=30)


@dataclass(frozen=True)
class Link:
    url: str
    video_id: str | None = None
    #: None when the feed knows this video. Its record counts, and expires by itself.
    title: str | None = None
    channel: str | None = None
    duration_s: float | None = None
    estimated_bytes: int | None = None
    license: str | None = None
    id: str = field(default_factory=new_id)
    checked_at: str = field(default_factory=utcnow)


#: In the order of the fields of Link.
_COLUMNS = "url, video_id, title, channel, duration_s, estimated_bytes, license, id, checked_at"


def save(link: Link) -> Link:
    """Store the latest answer about this address. An earlier id stays valid."""
    with connection() as conn:
        conn.execute(
            f"""
            INSERT INTO links ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                title = excluded.title, channel = excluded.channel,
                duration_s = excluded.duration_s, estimated_bytes = excluded.estimated_bytes,
                license = excluded.license, checked_at = excluded.checked_at
            """,  # noqa: S608 - fixed column names
            astuple(link),
        )
    saved = find(link.url)
    assert saved
    return saved


def set_size(url: str, size: int) -> None:
    """What a download found out, when the website had not told."""
    with connection() as conn:
        conn.execute("UPDATE links SET estimated_bytes = ? WHERE url = ?", (size, url))


def get(link_id: str) -> Link | None:
    return _one("id", link_id)


def find(url: str) -> Link | None:
    return _one("url", url)


def _one(column: str, value: str) -> Link | None:
    with connection() as conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM links WHERE {column} = ?",  # noqa: S608 - fixed names
            (value,),
        ).fetchone()
    return Link(*row) if row else None


def forget_old(now: datetime) -> None:
    unused, expired = ((now - age).isoformat(timespec="seconds") for age in (UNUSED, MAX_AGE))
    with connection() as conn:
        conn.execute(
            """
            DELETE FROM links WHERE checked_at < ? OR (
                checked_at < ? AND NOT EXISTS (SELECT 1 FROM sources WHERE sources.url = links.url)
            )
            """,
            (expired, unused),
        )
