"""Storage of the feed: sources, videos, marks, and quota (SPECIFICATION.md, chapter 6).

Everything that comes from YouTube is refreshed or deleted within 30 days. Two
things guard that: :func:`cleanup` deletes what has expired, and every read
leaves expired records out, so a feed that was closed for weeks never shows them.

Times are UTC text of a fixed length, which makes them comparable in SQL.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from . import connection, empty_log, links_store, rights_store, schema
from .migrations import clips, discover

#: YouTube API Services Developer Policies, III.E.4.d.
MAX_AGE = timedelta(days=30)
#: Refresh what the user keeps well before it expires.
REFRESH_AFTER = timedelta(days=20)
#: A list with an older ``as_of`` than this is read as if it is this old.
KEEP_LISTS = timedelta(days=2)
#: A record "refreshed" further ahead than this was written with a wrong clock.
CLOCK_TOLERANCE = timedelta(days=1)

SourceKind = Literal["popular", "topic", "channel"]
MarkState = Literal["seen", "saved", "hidden"]
View = Literal["default", "saved", "hidden", "mine"]
Bucket = Literal["search", "general"]


def stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds")


@dataclass(frozen=True)
class VideoDetails:
    """What YouTube tells about a video."""

    video_id: str
    title: str
    channel_id: str
    channel_title: str
    category_id: str | None
    thumbnail_url: str
    published_at: str
    duration_s: int
    view_count: int | None
    license: str
    live_state: str
    language: str | None


@dataclass(frozen=True)
class FeedVideo:
    """A stored video."""

    video_id: str
    title: str
    channel_id: str
    channel_title: str
    thumbnail_url: str
    published_at: str
    duration_s: int
    view_count: int | None
    license: str
    live_state: str
    language: str | None
    first_seen_at: str
    refreshed_at: str


@dataclass(frozen=True)
class FeedItem:
    video: FeedVideo
    mark: MarkState | None
    #: Clips the user already made of it.
    clip_count: int = 0
    sort_key: str = ""


@dataclass
class FeedSource:
    kind: SourceKind
    label: str
    params: dict[str, str]
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    enabled: bool = True
    created_at: str = ""
    last_attempt_at: str | None = None
    last_synced_at: str | None = None
    last_error: str | None = None


@dataclass(frozen=True)
class HiddenChannel:
    channel_id: str
    channel_title: str | None


@dataclass(frozen=True)
class FeedQuery:
    as_of: datetime
    default_region: str
    view: View = "default"
    source: str | None = None
    region: str | None = None
    category: str | None = None
    days: int | None = None
    min_duration_s: int = 0
    hide_live: bool = False
    language: str | None = None
    license: str | None = None


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------


def _source(row: sqlite3.Row) -> FeedSource:
    values: dict[str, Any] = dict(row)
    values["params"] = json.loads(values.pop("params_json"))
    values["enabled"] = bool(values["enabled"])
    return FeedSource(**values)


def list_sources(*, enabled_only: bool = False) -> list[FeedSource]:
    """All sources, popular first and then in the order they were added."""
    where = "WHERE enabled" if enabled_only else ""
    with connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM feed_sources {where} ORDER BY kind <> 'popular', created_at, rowid"  # noqa: S608
        ).fetchall()
    return [_source(row) for row in rows]


def get_source(source_id: str) -> FeedSource | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM feed_sources WHERE id = ?", (source_id,)).fetchone()
    return _source(row) if row else None


def add_source(source: FeedSource, now: datetime) -> FeedSource:
    source.created_at = stamp(now)
    with connection() as conn:
        conn.execute(
            "INSERT INTO feed_sources (id, kind, label, params_json, enabled, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                source.id,
                source.kind,
                source.label,
                json.dumps(source.params),
                source.enabled,
                source.created_at,
            ),
        )
    return source


def _forget_lists(conn: sqlite3.Connection, condition: str, *values: str) -> None:
    """Empty the lists of these sources, and make them due."""
    where = f"SELECT id FROM feed_sources WHERE {condition}"  # noqa: S608 - fixed texts below
    conn.execute(f"DELETE FROM feed_items WHERE feed_source_id IN ({where})", values)  # noqa: S608
    conn.execute(
        "UPDATE feed_sources SET last_attempt_at = NULL, last_synced_at = NULL, last_error = NULL"  # noqa: S608
        f" WHERE id IN ({where})",
        values,
    )


def region_changed() -> None:
    """Empty the lists that follow the region of the settings."""
    with connection() as conn:
        _forget_lists(conn, "kind <> 'channel' AND json_extract(params_json, '$.region') IS NULL")


def update_source(source: FeedSource) -> None:
    """Save what the user can change: label, parameters, and on or off.

    With other parameters the old list no longer belongs to this source. Whose
    channel it is changes nothing about the list.
    """
    same = "json_remove(params_json, '$.own') = json_remove(?, '$.own')"
    with connection() as conn:
        _forget_lists(conn, f"id = ? AND NOT {same}", source.id, json.dumps(source.params))
        conn.execute(
            "UPDATE feed_sources SET label = ?, params_json = ?, enabled = ? WHERE id = ?",
            (source.label, json.dumps(source.params), source.enabled, source.id),
        )


def delete_source(source_id: str) -> bool:
    with connection() as conn:
        return conn.execute("DELETE FROM feed_sources WHERE id = ?", (source_id,)).rowcount > 0


def count_topics() -> int:
    with connection() as conn:
        count: int = conn.execute(
            "SELECT count(*) FROM feed_sources WHERE kind = 'topic' AND enabled"
        ).fetchone()[0]
    return count


def source_failed(source_id: str, code: str, attempted_at: datetime | None) -> None:
    """Remember an error. Without ``attempted_at`` the source stays due."""
    with connection() as conn:
        conn.execute(
            "UPDATE feed_sources SET last_error = ?,"
            " last_attempt_at = coalesce(?, last_attempt_at) WHERE id = ?",
            (code, stamp(attempted_at) if attempted_at else None, source_id),
        )


# --------------------------------------------------------------------------
# Videos
# --------------------------------------------------------------------------

_COLUMNS = [column.name for column in fields(VideoDetails)]
_UPSERT = f"""
    INSERT INTO feed_videos ({", ".join(_COLUMNS)}, first_seen_at, refreshed_at)
    VALUES ({", ".join(f":{name}" for name in _COLUMNS)}, :now, :now)
    ON CONFLICT (video_id) DO UPDATE SET
        {", ".join(f"{name} = excluded.{name}" for name in _COLUMNS[1:])},
        refreshed_at = excluded.refreshed_at
"""  # noqa: S608 - column names from the dataclass above


def _save_videos(
    conn: sqlite3.Connection, videos: Iterable[VideoDetails], gone: Iterable[str], now: datetime
) -> None:
    conn.executemany(_UPSERT, [vars(video) | {"now": stamp(now)} for video in videos])
    conn.executemany("DELETE FROM feed_videos WHERE video_id = ?", [(video,) for video in gone])


def save_videos(videos: Iterable[VideoDetails], gone: Iterable[str], now: datetime) -> None:
    """Store fresh details, and delete videos that YouTube no longer returns."""
    with connection() as conn:
        _save_videos(conn, videos, gone, now)


def save_list(
    source_id: str,
    video_ids: list[str],
    videos: Iterable[VideoDetails],
    now: datetime,
    *,
    label: str | None = None,
) -> None:
    """Store the answer of YouTube for one source, in the order of YouTube."""
    known = {video.video_id: video for video in videos}
    synced_at = stamp(now)
    with connection() as conn:
        updated = conn.execute(
            "UPDATE feed_sources SET last_synced_at = ?, last_attempt_at = ?, last_error = NULL,"
            " label = coalesce(?, label) WHERE id = ?",
            (synced_at, synced_at, label, source_id),
        )
        if updated.rowcount == 0:
            return  # deleted while the sync was running
        _save_videos(conn, known.values(), [v for v in video_ids if v not in known], now)
        if not known:  # without rows the previous list would stay the current one
            conn.execute("DELETE FROM feed_items WHERE feed_source_id = ?", (source_id,))
        conn.executemany(
            "INSERT OR IGNORE INTO feed_items (feed_source_id, synced_at, video_id, position)"
            " VALUES (?, ?, ?, ?)",
            [
                (source_id, synced_at, video_id, position)
                for position, video_id in enumerate(video_ids)
                if video_id in known
            ],
        )


def _fresh(now: datetime) -> tuple[str, dict[str, str]]:
    condition = "(v.refreshed_at > :expired AND v.refreshed_at < :impossible)"
    return condition, {
        "expired": stamp(now - MAX_AGE),
        "impossible": stamp(now + CLOCK_TOLERANCE),
    }


def cleanup(now: datetime) -> None:
    """Delete everything from YouTube that was not refreshed in the last 30 days.

    What other websites told about a pasted link gets the same care.
    """
    fresh, limits = _fresh(now)
    limits["lists"] = stamp(now - KEEP_LISTS)
    with connection() as conn:
        before = conn.total_changes
        conn.execute(f"DELETE FROM feed_videos AS v WHERE NOT {fresh}", limits)  # noqa: S608
        conn.execute(
            f"UPDATE feed_hidden_channels AS v SET channel_title = NULL"  # noqa: S608
            f" WHERE channel_title IS NOT NULL AND NOT {fresh}",  # noqa: S608
            limits,
        )
        # A channel name comes from YouTube. The ID stays: it is the user's choice.
        conn.execute(
            """
            UPDATE feed_sources SET label = json_extract(params_json, '$.channel_id')
            WHERE kind = 'channel' AND label <> json_extract(params_json, '$.channel_id')
              AND coalesce(last_synced_at, created_at) NOT BETWEEN :expired AND :impossible
            """,
            limits,
        )
        # Keep the list that was current at the oldest `as_of` still served.
        conn.execute(
            """
            DELETE FROM feed_items WHERE synced_at < (
                SELECT max(other.synced_at) FROM feed_items AS other
                WHERE other.feed_source_id = feed_items.feed_source_id
                  AND other.synced_at <= :lists
            )
            """,
            limits,
        )
    links_store.forget_old(now)
    rights_store.follow_feed()
    if conn.total_changes != before:
        empty_log()


_DELETE_ALL = (
    "DELETE FROM feed_videos",
    "DELETE FROM feed_items",
    "DELETE FROM feed_marks",
    "DELETE FROM feed_hidden_channels",
    "DELETE FROM feed_sources WHERE kind = 'channel'",
)


def delete_all(now: datetime) -> None:
    """Delete all data from YouTube, also from the backups of the database. The
    user's own topics stay, and fill again after the normal interval or when the
    user asks for it."""
    with connection() as conn:
        for statement in _DELETE_ALL:
            conn.execute(statement)
        conn.execute("DELETE FROM links WHERE video_id IS NOT NULL")
        conn.execute(
            "UPDATE feed_sources SET last_synced_at = NULL, last_error = NULL, last_attempt_at = ?",
            (stamp(now),),
        )
    rights_store.follow_feed()
    empty_log()
    schema.change_backups([(discover.SQL, _DELETE_ALL), (clips.SQL, clips.REMOVE_API_DATA)])


_VIDEO_FIELDS = [column.name for column in fields(FeedVideo)]


def _item(row: sqlite3.Row, sort_key: str = "") -> FeedItem:
    video = FeedVideo(**{name: row[name] for name in _VIDEO_FIELDS})
    return FeedItem(video, row["mark"], row["clip_count"], sort_key)


def get_item(video_id: str, now: datetime | None = None) -> FeedItem | None:
    fresh, limits = _fresh(now or datetime.now(UTC))
    with connection() as conn:
        row = conn.execute(
            f"SELECT v.*, m.state AS mark, {_CLIPS} AS clip_count FROM feed_videos v"  # noqa: S608
            f" LEFT JOIN feed_marks m USING (video_id) WHERE v.video_id = :id AND {fresh}",
            limits | {"id": video_id},
        ).fetchone()
    return _item(row) if row else None


def get_video(video_id: str) -> FeedVideo | None:
    """A video from the feed, or None when it is unknown or has expired."""
    item = get_item(video_id)
    return item.video if item else None


# --------------------------------------------------------------------------
# The feed
# --------------------------------------------------------------------------

#: A channel the user marked as their own.
OWN = "(json_extract(s.params_json, '$.own') IS NOT NULL)"

#: The order of YouTube. Lists of several sources are zipped together: first the
#: number one of every source, then every number two. A video in more than one list
#: gets its best place.
_FROM_LISTS = """
    FROM (
        SELECT feed_source_id, max(synced_at) AS synced_at FROM feed_items
        WHERE synced_at <= :as_of GROUP BY feed_source_id
    )
    JOIN feed_items i USING (feed_source_id, synced_at)
    JOIN feed_sources s ON s.id = i.feed_source_id AND s.enabled
    JOIN feed_videos v USING (video_id)
    LEFT JOIN feed_marks m USING (video_id)
    WHERE coalesce(m.state, '') <> 'hidden'
      AND v.channel_id NOT IN (SELECT channel_id FROM feed_hidden_channels)
"""
_LISTS = f"""
    SELECT v.*, m.state AS mark, min(printf('%05d %d %s %s',
        i.position, s.kind <> 'popular', s.created_at, s.id)) AS sort_key
{_FROM_LISTS}"""
_CLIPS = """
    (SELECT count(*) FROM sources JOIN jobs ON jobs.source_id = sources.id
        JOIN clips ON clips.job_id = jobs.id WHERE sources.video_id = v.video_id)
"""
#: Videos without clips first, and of those the newest.
_MINE = f"""
    SELECT v.*, m.state AS mark,
        ({_CLIPS} = 0) || ' ' || v.published_at || ' ' || v.video_id AS sort_key
{_FROM_LISTS}"""
_MARKED = """
    SELECT v.*, m.state AS mark, m.updated_at || ' ' || v.video_id AS sort_key
    FROM feed_marks m JOIN feed_videos v USING (video_id)
    WHERE m.state = :view
"""


def _select(query: FeedQuery, now: datetime) -> tuple[str, dict[str, Any]]:
    fresh, params = _fresh(now)
    conditions = [fresh]
    values: dict[str, Any] = params | {
        "view": query.view,
        "as_of": stamp(max(query.as_of, now - KEEP_LISTS)),
    }

    def where(condition: str, **extra: Any) -> None:
        conditions.append(condition)
        values.update(extra)

    if query.view == "mine":
        where(OWN)
    if query.view == "default":
        if query.source:
            where("s.id = :source", source=query.source)
        else:  # the user's own videos are not ideas from others
            where(f"NOT {OWN}")
        if query.region:
            where(
                "s.kind <> 'channel'"
                " AND coalesce(json_extract(s.params_json, '$.region'), :default_region) = :region",
                region=query.region,
                default_region=query.default_region,
            )
    if query.category:
        where("v.category_id = :category", category=query.category)
    if query.days:
        where("v.published_at >= :since", since=stamp(query.as_of - timedelta(days=query.days)))
    if query.min_duration_s:
        # A live or planned broadcast has no length yet.
        where(
            "(v.duration_s >= :min_duration OR v.live_state <> 'none')",
            min_duration=query.min_duration_s,
        )
    if query.hide_live:
        where("v.live_state = 'none'")
    if query.language:
        where("(v.language = :lang OR v.language LIKE :lang || '-%')", lang=query.language)
    if query.license:
        where("v.license = :license", license=query.license)

    base = {"default": _LISTS, "mine": _MINE}.get(query.view, _MARKED)
    grouping = " GROUP BY v.video_id" if query.view in ("default", "mine") else ""
    return f"{base} AND {' AND '.join(conditions)}{grouping}", values


def feed(
    query: FeedQuery, now: datetime, *, limit: int, after: str | None = None
) -> tuple[list[FeedItem], int]:
    """One page of the feed after ``after`` (a sort key), and the total number."""
    select, values = _select(query, now)
    direction, compare = ("ASC", ">") if query.view == "default" else ("DESC", "<")
    page = f"""
        SELECT v.*, {_CLIPS} AS clip_count FROM feed v
        WHERE :after IS NULL OR sort_key {compare} :after
    """  # noqa: S608
    with connection() as conn:
        total = conn.execute(f"SELECT count(*) FROM ({select})", values).fetchone()[0]  # noqa: S608
        rows = conn.execute(
            f"WITH feed AS ({select}) {page} ORDER BY sort_key {direction} LIMIT :limit",
            values | {"after": after, "limit": limit},
        ).fetchall()
    return [_item(row, row["sort_key"]) for row in rows], total


def count_new(query: FeedQuery, since: datetime, now: datetime) -> int:
    """Videos in the feed that were first found after ``since`` and not seen yet."""
    select, values = _select(query, now)
    with connection() as conn:
        count: int = conn.execute(
            f"SELECT count(*) FROM ({select}) WHERE mark IS NULL AND first_seen_at > :moment",  # noqa: S608
            values | {"moment": stamp(since)},
        ).fetchone()[0]
    return count


# --------------------------------------------------------------------------
# Choices of the user
# --------------------------------------------------------------------------


def set_mark(video_id: str, state: MarkState, now: datetime) -> None:
    with connection() as conn:
        conn.execute(
            "INSERT INTO feed_marks VALUES (?, ?, ?) ON CONFLICT (video_id)"
            " DO UPDATE SET state = excluded.state, updated_at = excluded.updated_at",
            (video_id, state, stamp(now)),
        )


def mark_seen(video_ids: Iterable[str], now: datetime) -> None:
    """Take the "new" label away. Saved and hidden videos keep their mark."""
    with connection() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO feed_marks VALUES (?, 'seen', ?)",
            [(video_id, stamp(now)) for video_id in video_ids],
        )


def marks_to_refresh(now: datetime, limit: int) -> list[str]:
    """Saved and hidden videos whose details are missing or about to expire.

    Random, so videos that no longer exist cannot keep the others from their turn.
    """
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT video_id FROM feed_marks LEFT JOIN feed_videos USING (video_id)
            WHERE state IN ('saved', 'hidden') AND coalesce(refreshed_at, '') <= ?
            ORDER BY random() LIMIT ?
            """,
            (stamp(now - REFRESH_AFTER), limit),
        ).fetchall()
    return [row["video_id"] for row in rows]


def hide_channel(channel_id: str, now: datetime) -> None:
    with connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO feed_hidden_channels
                (channel_id, channel_title, refreshed_at, hidden_at)
            SELECT :id, max(channel_title), coalesce(max(refreshed_at), :now), :now
            FROM feed_videos WHERE channel_id = :id
            """,
            {"id": channel_id, "now": stamp(now)},
        )


def show_channel(channel_id: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM feed_hidden_channels WHERE channel_id = ?", (channel_id,))


def list_hidden_channels() -> list[HiddenChannel]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT channel_id, channel_title FROM feed_hidden_channels ORDER BY hidden_at DESC"
        ).fetchall()
    return [HiddenChannel(**dict(row)) for row in rows]


def hidden_channels_to_refresh(now: datetime, limit: int) -> list[str]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT channel_id FROM feed_hidden_channels"
            " WHERE refreshed_at <= ? OR channel_title IS NULL ORDER BY random() LIMIT ?",
            (stamp(now - REFRESH_AFTER), limit),
        ).fetchall()
    return [row["channel_id"] for row in rows]


def save_channel_titles(titles: dict[str, str], now: datetime) -> None:
    with connection() as conn:
        conn.executemany(
            "UPDATE feed_hidden_channels SET channel_title = ?, refreshed_at = ?"
            " WHERE channel_id = ?",
            [(title, stamp(now), channel_id) for channel_id, title in titles.items()],
        )


# --------------------------------------------------------------------------
# Quota
# --------------------------------------------------------------------------


def take_quota(day: str, bucket: Bucket, *, manual: bool, limit: int, automatic: int) -> bool:
    """Count one unit, unless the day's limit or the share for automatic use is reached.

    One statement, so two calls at the same time cannot both take the last unit.
    """
    with connection() as conn:
        taken = conn.execute(
            """
            INSERT INTO quota_usage (day_pacific, bucket, used, manual) VALUES (?, ?, 1, ?)
            ON CONFLICT (day_pacific, bucket) DO UPDATE
            SET used = used + 1, manual = manual + excluded.manual
            WHERE used < ? AND (excluded.manual OR used - manual < ?)
            """,
            (day, bucket, manual, limit, automatic),
        )
        return taken.rowcount > 0


def return_quota(day: str, bucket: Bucket, *, manual: bool) -> None:
    with connection() as conn:
        conn.execute(
            "UPDATE quota_usage SET used = used - 1, manual = manual - ?"
            " WHERE day_pacific = ? AND bucket = ?",
            (manual, day, bucket),
        )


def quota_used(day: str) -> dict[str, int]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT bucket, used FROM quota_usage WHERE day_pacific = ?", (day,)
        ).fetchall()
    return {"search": 0, "general": 0} | {row["bucket"]: row["used"] for row in rows}
