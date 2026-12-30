"""Clips, rights, and a connection to the fake Postiz, for the publish tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fake_postiz import FakePostiz

from trendknip import config, paths
from trendknip.db import store
from trendknip.db.models import Clip, Export, Job, Source, new_id, utcnow
from trendknip.db.rights_store import Rights

YOUTUBE = {"integration_id": "ch-youtube", "title": "Een titel", "settings": {"type": "public"}}
INSTAGRAM = {"integration_id": "ch-instagram", "settings": {"post_type": "post"}}
LINKEDIN = {"integration_id": "ch-linkedin"}
TIKTOK = {
    "integration_id": "ch-tiktok",
    "settings": {
        "privacy_level": "SELF_ONLY",
        "duet": False,
        "stitch": False,
        "comment": True,
        "brand_content_toggle": False,
        "brand_organic_toggle": False,
        "content_posting_method": "DIRECT_POST",
    },
}


def use_server(url: str) -> None:
    settings = config.load()
    settings.publish.postiz_mode = "self_hosted"
    settings.publish.postiz_url = url
    config.save(settings)


def make_clip(*, exported: bool = True, size: int = 1000, **values: Any) -> Clip:
    source = store.create_source(Source(id=new_id(), type="upload", path="video.mp4"))
    job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
    clip = Clip(
        **{
            "id": new_id(),
            "job_id": job.id,
            "start_s": 0,
            "end_s": 30,
            "title": "Een clip",
            "status": "kept",
            **values,
        }
    )
    store.replace_clips(job.id, [clip])
    if exported:
        add_export(clip.id, size=size)
    return clip


def add_export(clip_id: str, *, size: int = 1000, created_at: str | None = None) -> Export:
    file = paths.exports_dir() / f"{new_id()}.mp4"
    write_video(file, size)
    return store.create_export(
        Export(
            id=new_id(),
            clip_id=clip_id,
            path=str(file),
            size_bytes=size,
            created_at=created_at or utcnow(),
        )
    )


def write_video(file: Path, size: int) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("wb") as handle:
        handle.write(b"\0\0\0\x18ftypisom")
        handle.truncate(size)


def rights(basis: str = "own", attribution: str = "") -> Rights:
    return Rights(basis=basis, note="", attribution=attribution, confirmed_at=utcnow())  # type: ignore[arg-type]


def later(**delta: float) -> str:
    return (datetime.now(UTC) + timedelta(**(delta or {"days": 1}))).isoformat(timespec="seconds")


def request(clip: Clip, *channels: dict[str, Any], mode: str = "draft", **extra: Any) -> dict:
    items = [{"clip_id": clip.id, "content": "Tekst", **c} for c in channels or (LINKEDIN,)]
    if mode == "schedule":
        extra.setdefault("scheduled_at", later())
    if mode == "now":
        extra.setdefault("confirmed", True)
    return {"mode": mode, "items": items, **extra}


def one_per_channel(fake: FakePostiz) -> bool:
    channels = [post["integration"]["id"] for post in fake.posts]
    return len(channels) == len(set(channels))
