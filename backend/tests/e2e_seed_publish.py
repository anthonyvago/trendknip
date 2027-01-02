"""Clips and a fake Postiz for the interface tests of the Publish screen.

The app itself runs unchanged, up to the address of Postiz. The tests prepare a
situation and look at the result through ``/api/test/publish``, which only exists
in this test server.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from fake_postiz import FakePostiz
from fastapi import APIRouter
from media_files import make_video
from publish_fixtures import add_export, rights

from trendknip import config, paths
from trendknip.api import api_router
from trendknip.db import connection, rights_store, store
from trendknip.db.models import Clip, ClipEdit, Framing, Job, Source
from trendknip.jobs.exports import exports
from trendknip.pipeline import editing
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.publish.sender import sender

router = APIRouter(prefix="/api/test/publish")
fake = FakePostiz()

OWN = rights()
CREATIVE_COMMONS = rights("creative_commons", "Bron: Open Atelier, CC BY")
PERMISSION = replace(rights("permission"), note="Mail van 12 mei", contribution=["voice"])


@dataclass(frozen=True)
class Video:
    title: str
    rights: rights_store.Rights
    exists: bool = True


VIDEOS = {
    "publish-own": Video("Werkbank bouwen, deel 1", OWN),
    "publish-cc": Video("Open Atelier: hout kiezen", CREATIVE_COMMONS),
    "publish-permission": Video("Interview met een meubelmaker", PERMISSION),
    "publish-gone": Video("Oude opname", OWN, exists=False),
}
#: Per clip: its video, title, and hook.
CLIPS = {
    "publish-bench": ("publish-own", "Zo werkt een goede werkbank", "Bouw je eigen werkbank."),
    "publish-sand": ("publish-own", "Schuren zonder stof", "Zo blijft je werkplaats schoon."),
    "publish-wood": ("publish-cc", "Welk hout kies je?", "Eiken of vuren?"),
    "publish-chair": ("publish-permission", "Een stoel zonder schroeven", "Alles is hout."),
    "publish-glue": ("publish-gone", "Drie fouten met houtlijm", "Lijm houdt niet van haast."),
}
EXPORTED = ("publish-bench", "publish-wood", "publish-chair")


def _clear() -> None:
    sender.wait()
    for task in exports.tasks():
        task.ended.wait()
    sender._blocked_until.clear()
    fake.posts, fake.media, fake.limit = [], {}, None
    fake.calls.clear()
    fake._traps.clear()
    with connection() as conn:
        conn.execute("DELETE FROM publications")
        for video_id in VIDEOS:
            conn.execute("DELETE FROM sources WHERE id = ?", (video_id,))


def _seed() -> None:
    file = paths.media_dir() / "publish.mp4"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        make_video(file, size="640x360", fps="15", duration_s=8)
    for video_id, video in VIDEOS.items():
        path = file if video.exists else file.with_name("gone.mp4")
        store.create_source(
            Source(
                id=video_id,
                type="upload",
                path=str(path),
                title=video.title,
                duration_s=8,
                file_state="present" if video.exists else "removed",
            )
        )
        rights_store.save(video_id, video.rights)
        # Every video has one finished job, with the same ID.
        store.create_job(Job(id=video_id, source_id=video_id, status="done"))
        words = [Word(f"woord{second}", second, second + 0.8) for second in range(8)]
        Transcript(words=words).save(editing.transcript_file(video_id))
        store.replace_clips(video_id, _clips_of(video_id))
    for clip_id in CLIPS:
        # Following faces takes long and is not what these tests are about.
        store.upsert_clip_edit(ClipEdit(clip_id=clip_id, framing=Framing(mode="center")))
    for clip_id in EXPORTED:
        add_export(clip_id)


def _clips_of(video_id: str) -> list[Clip]:
    return [
        Clip(
            id=clip_id,
            job_id=video_id,
            start_s=1,
            end_s=5,
            start_word=1,
            end_word=4,
            title=title,
            hook=hook,
            titles=[title, f"{title}, deel twee", "Dit wist je nog niet"],
            description=hook,
            hashtags=["werkplaats"],
            status="kept",
        )
        for clip_id, (source_id, title, hook) in CLIPS.items()
        if source_id == video_id
    ]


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
    return {"address": fake.address, "posts": posts, "uploads": len(fake.media)}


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


@router.post("/many", status_code=204)
def many(payload: dict[str, int]) -> None:
    """More clips, exported and uploaded by hand, each with a higher score."""
    clips = []
    for number in range(payload["clips"]):
        clip = _clips_of("publish-own")[0]
        title = f"Tip {number + 1} voor je werkplaats"
        name = f"publish-tip-{number}"
        clips.append(replace(clip, id=name, title=title, status="exported", score=number))
    store.replace_clips("publish-own", clips)
    for clip in clips:
        add_export(clip.id)


def install() -> None:
    url = fake.start().url

    def use(settings: config.Settings) -> config.Settings:
        settings.publish.postiz_url = url
        return settings

    config.update(use)
    api_router.include_router(router)
