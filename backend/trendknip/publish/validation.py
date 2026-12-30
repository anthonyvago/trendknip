"""Every reason why a request cannot be published, found before any upload."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, Field

from ..db import publish_store, rights_store, store
from ..db.models import Clip
from ..db.publish_store import Mode
from ..db.rights_store import Rights
from . import exports
from .client import MAX_UPLOAD_BYTES, RemoteChannel
from .providers import PROVIDERS, Provider, invalid_settings, text_length

#: Index of problems that are about the request as a whole.
WHOLE_REQUEST = -1

_Add = Callable[..., None]
_Text = Annotated[str, Field(max_length=100_000)]


class PublishItem(BaseModel):
    clip_id: str
    integration_id: str
    #: The final text, hashtags and attribution included.
    content: _Text
    title: _Text = ""
    attribution: _Text = ""
    settings: dict[str, Any] = Field(default_factory=dict)


class PublishRequest(BaseModel):
    mode: Mode
    scheduled_at: AwareDatetime | None = None
    confirmed: bool = False
    #: The user's answer to "What do you add yourself?".
    own_contribution: _Text = ""
    items: list[PublishItem] = Field(min_length=1, max_length=200)

    def moment(self) -> str | None:
        """The planned time, in the form the database stores."""
        if self.scheduled_at is None or self.mode == "now":
            return None
        return self.scheduled_at.astimezone(UTC).isoformat(timespec="seconds")


class Problem(BaseModel):
    index: int
    field: str
    code: str
    limit: int | None = None


def in_past(moment: str) -> bool:
    return datetime.fromisoformat(moment) <= datetime.now(UTC)


def rights_of(clip: Clip) -> Rights | None:
    job = store.get_job(clip.job_id)
    return rights_store.get_rights(job.source_id) if job else None


def needs_attribution(rights: Rights) -> bool:
    """Creative Commons always; a permission only when that was agreed."""
    return rights.basis == "creative_commons" or (
        rights.basis == "permission" and bool(rights.attribution.strip())
    )


def find_problems(request: PublishRequest, channels: list[RemoteChannel]) -> list[Problem]:
    problems: list[Problem] = []
    moment = request.moment()
    if request.mode == "schedule" and moment is None:
        problems.append(Problem(index=WHOLE_REQUEST, field="scheduled_at", code="date_required"))
    elif request.mode == "schedule" and moment is not None and in_past(moment):
        problems.append(Problem(index=WHOLE_REQUEST, field="scheduled_at", code="date_in_past"))

    by_id = {channel.id: channel for channel in channels}
    seen: set[tuple[str, str]] = set()
    material_of_others = False

    for index, item in enumerate(request.items):

        def add(field: str, code: str, limit: int | None = None, index: int = index) -> None:
            problems.append(Problem(index=index, field=field, code=code, limit=limit))

        clip = store.get_clip(item.clip_id)
        if clip is None or clip.status not in ("kept", "exported"):
            add("clip_id", "clip_not_approved")
        if clip is not None:
            _check_file(clip, add)
            rights = rights_of(clip)
            if rights is None:
                add("clip_id", "rights_required")
            else:
                material_of_others = material_of_others or rights.basis != "own"
                if needs_attribution(rights) and not _contains(item.content, item.attribution):
                    add("attribution", "attribution_required")

        channel = by_id.get(item.integration_id)
        if channel is None or channel.disabled or channel.refreshNeeded:
            add("integration_id", "channel_disabled")
        elif channel.identifier not in PROVIDERS:
            add("integration_id", "channel_unsupported")
        else:
            _check_texts(item, PROVIDERS[channel.identifier], add)
            for name in invalid_settings(channel.identifier, item.settings):
                add(f"settings.{name}", "setting_required")

        key = (item.clip_id, item.integration_id)
        if key in seen or _already_there(item, request.mode, moment):
            add("integration_id", "duplicate")
        seen.add(key)

    if material_of_others and not request.own_contribution.strip():
        problems.append(
            Problem(index=WHOLE_REQUEST, field="own_contribution", code="own_contribution_required")
        )
    return problems


def _check_file(clip: Clip, add: _Add) -> None:
    export = exports.current(clip.id)
    if export is None:
        if exports.render is None:
            add("clip_id", "not_exported")
    elif export.size_bytes > MAX_UPLOAD_BYTES:
        add("clip_id", "file_too_large", MAX_UPLOAD_BYTES)


def _check_texts(item: PublishItem, provider: Provider, add: _Add) -> None:
    if text_length(item.content) > provider.text_limit:
        add("content", "text_too_long", provider.text_limit)
    if any(char in item.content for char in provider.forbidden):
        add("content", "forbidden_characters")

    if provider.title_limit is None:
        return
    title = item.title.strip()
    if not title:
        add("title", "title_required")
    elif len(title) > provider.title_limit:
        add("title", "title_too_long", provider.title_limit)
    if any(char in title for char in provider.forbidden):
        add("title", "forbidden_characters")


def _contains(content: str, attribution: str) -> bool:
    wanted = " ".join(attribution.split())
    return bool(wanted) and wanted in " ".join(content.split())


def _already_there(item: PublishItem, mode: str, moment: str | None) -> bool:
    """Catches a request that arrives twice, and a second try next to an open one."""
    for other in publish_store.list_for_clip(item.clip_id, item.integration_id):
        if other.sending or other.error_code == "unknown_outcome":
            return True
        same = (other.mode, other.content, other.scheduled_at) == (mode, item.content, moment)
        if same and other.status != "failed":
            return True
    return False
