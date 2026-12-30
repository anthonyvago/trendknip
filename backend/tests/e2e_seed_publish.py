"""Clips and a fake Postiz for the interface tests of the Publish screen.

The app itself runs unchanged, up to the address of Postiz. The tests prepare a
situation and look at the result through ``/api/test/publish``, which only exists
in this test server.
"""

from __future__ import annotations

from typing import Any

from fake_postiz import FakePostiz
from fastapi import APIRouter
from publish_fixtures import add_export, rights, stand_ins

from trendknip.api import api_router
from trendknip.db import connection, rights_store, store
from trendknip.db.models import Clip, Job, Source
from trendknip.publish import address
from trendknip.publish.sender import sender

router = APIRouter(prefix="/api/test/publish")
fake = FakePostiz()

ATTRIBUTION = "Bron: Open Atelier, CC BY"
SOURCES = {
    "publish-own": ("Werkbank bouwen, deel 1", rights()),
    "publish-cc": ("Open Atelier: hout kiezen", rights("creative_commons", ATTRIBUTION)),
}
CLIPS = {
    "publish-own": [
        ("publish-bench", "Zo werkt een goede werkbank", "Bouw je eigen werkbank."),
        ("publish-glue", "Drie fouten met houtlijm", "Lijm houdt niet van haast."),
    ],
    "publish-cc": [("publish-wood", "Welk hout kies je?", "Eiken of vuren?")],
}
#: Its video is gone as well, so it cannot be exported while publishing.
NOT_EXPORTED = "publish-glue"


def _clear() -> None:
    sender.wait()
    sender._blocked_until.clear()
    fake.posts, fake.media, fake.limit = [], {}, None
    fake.calls.clear()
    fake._traps.clear()
    with connection() as conn:
        conn.execute("DELETE FROM publications")
        for source_id in SOURCES:
            conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))


def _seed() -> None:
    for source_id, (title, _) in SOURCES.items():
        store.create_source(Source(id=source_id, type="upload", path="video.mp4", title=title))
        # Finished jobs have the same ID as their source here, one each.
        store.create_job(Job(id=source_id, source_id=source_id, status="done"))
        clips = [
            Clip(id=id_, job_id=source_id, start_s=12, end_s=54, title=t, hook=hook, status="kept")
            for id_, t, hook in CLIPS[source_id]
        ]
        store.replace_clips(source_id, clips)
        for clip in clips:
            if clip.id != NOT_EXPORTED:
                add_export(clip.id)


@router.post("", status_code=204)
def reset() -> None:
    _clear()
    _seed()


@router.delete("", status_code=204)
def clear() -> None:
    _clear()


@router.get("")
def in_postiz() -> dict[str, Any]:
    """What arrived in Postiz."""
    posts = [
        {
            "channel": post["integration"]["id"],
            "state": post["state"],
            "date": post["publishDate"],
            "text": fake.text_of(post),
            "settings": post["settings"],
        }
        for post in fake.posts
    ]
    return {"posts": posts, "uploads": len(fake.media)}


@router.post("/exports/{clip_id}", status_code=204)
def export(clip_id: str) -> None:
    """In place of rendering a video."""
    add_export(clip_id)


@router.post("/cut", status_code=204)
def cut(payload: dict[str, Any]) -> None:
    """Break the connection during the next ``call``."""
    fake.cut(payload["call"], payload["phase"])


@router.post("/refuse", status_code=204)
def refuse(payload: dict[str, Any]) -> None:
    """Refuse the next post, with an explanation."""
    fake.answer("POST /posts", 400, {"message": payload["message"]}, phase="received")


@router.post("/limit", status_code=204)
def limit(payload: dict[str, Any]) -> None:
    """Accept this many posts per hour. None also ends a running wait."""
    fake.limit = payload["posts"]
    if fake.limit is None:
        sender._blocked_until.clear()


@router.post("/age", status_code=204)
def age(payload: dict[str, list[str]]) -> None:
    """Move these moments of every publication two days back."""
    with connection() as conn:
        for name in set(payload["moments"]) & {"scheduled_at", "failed_at"}:
            # The same form as the app stores: in UTC, with an offset.
            conn.execute(
                f"UPDATE publications SET {name} = "  # noqa: S608 - fixed names
                f"strftime('%Y-%m-%dT%H:%M:%S+00:00', {name}, '-2 days') WHERE {name} IS NOT NULL"
            )


@router.delete("/posts", status_code=204)
def delete_in_postiz() -> None:
    """Someone deletes every post in Postiz itself."""
    fake.posts = []


@router.post("/release", status_code=204)
def release(payload: dict[str, Any]) -> None:
    """The platforms publish everything that waits."""
    for post in fake.posts:
        if post["state"] == "QUEUE":
            post |= {"state": "PUBLISHED", "releaseURL": payload["url"]}


def install() -> None:
    address.CLOUD_URL = fake.start().url
    api_router.include_router(router)

    # These parts of phase 2 and 4 are not in this branch.
    stand_ins(setattr)
    rights_store.get = lambda source_id: SOURCES[source_id][1] if source_id in SOURCES else None
