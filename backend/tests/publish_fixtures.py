"""Clips, rights, and a connection to the fake Postiz, for the publish tests."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fake_postiz import FakePostiz

from trendknip import config, paths
from trendknip.db import rights_store, store
from trendknip.db.models import Clip, ClipEdit, Export, Job, Source, new_id, utcnow
from trendknip.db.rights_store import Rights
from trendknip.jobs import exports as export_jobs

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


def look_of(clip: Clip, edit: ClipEdit | None) -> str:
    """Everything that is visible in an export, like the fingerprint of the real module."""
    words = sorted(edit.word_edits.items()) if edit else []
    return repr((clip.start_s, clip.end_s, words))


def is_current(export: Export, clip: Clip, edit: ClipEdit) -> bool:
    return Path(f"{export.path}.look").read_text() == look_of(clip, edit)


def stand_ins(replace: Callable[[object, str, object], None]) -> None:
    """The parts of other phases that publishing needs. Every source is the user's own."""
    replace(rights_store, "get", lambda _: rights())
    replace(export_jobs, "is_current", is_current)
    replace(export_jobs, "render_clip", add_export)


def make_clip(
    *, exported: bool = True, source_kept: bool = True, size: int = 1000, **values: Any
) -> Clip:
    video = paths.media_dir() / f"{new_id()}.mp4"
    if source_kept:
        write_video(video, 1000)
    source = store.create_source(Source(id=new_id(), type="upload", path=str(video)))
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


def add_export(clip_id: str, *, size: int = 1000) -> Export:
    file = paths.exports_dir() / f"{new_id()}.mp4"
    write_video(file, size)
    clip = store.get_clip(clip_id)
    assert clip is not None
    look = look_of(clip, store.get_clip_edit(clip_id))
    Path(f"{file}.look").write_text(look)
    return store.create_export(
        Export(
            id=new_id(),
            clip_id=clip_id,
            path=str(file),
            size_bytes=size,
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
