"""Every reason why a request cannot be published, found before any upload."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field

from ..db import publish_store, rights_store, store
from ..db.models import Clip
from ..db.publish_store import Mode
from ..db.rights_store import Rights
from . import exports
from .client import MAX_UPLOAD_BYTES, RemoteChannel
from .providers import PROVIDERS, Provider, clean, invalid_settings, text_length

#: Index of problems that are about the request as a whole.
WHOLE_REQUEST = -1

FARTHEST = timedelta(days=365)

#: Also half a character: a database cannot store it, and Postiz cannot read it.
_UNUSABLE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")

#: Settings that make a platform drop the text, and the attribution with it.
_WITHOUT_TEXT = {"post_type": "story", "content_posting_method": "UPLOAD"}


def _printable(text: str) -> str:
    if _UNUSABLE.search(text):
        raise ValueError("Control characters are not allowed.")
    return text


_Text = Annotated[str, Field(max_length=100_000), AfterValidator(_printable)]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")]
_Add = Callable[..., None]


class PublishItem(BaseModel):
    clip_id: Id
    integration_id: Id
    #: The final text, hashtags and attribution included.
    content: _Text
    title: _Text = ""
    settings: dict[str, Any] = Field(default_factory=dict)
    #: Its own moment, when the clips of one request are spread over days.
    scheduled_at: AwareDatetime | None = None


class PublishRequest(BaseModel):
    mode: Mode
    scheduled_at: AwareDatetime | None = None
    confirmed: bool = False
    #: The user's answer to "What do you add yourself?".
    own_contribution: _Text = ""
    items: list[PublishItem] = Field(min_length=1, max_length=200)
    #: The publication this is a changed version of. Then there is one item, for the
    #: same clip and channel.
    replaces: Id | None = None
    #: Risks of replacing that the user agreed to, by their error code.
    accept: list[str] = Field(default_factory=list)

    def moment(self, item: PublishItem) -> str | None:
        """The planned time of an item, in the form the database stores."""
        planned = item.scheduled_at or self.scheduled_at
        if planned is None or self.mode == "now":
            return None
        return planned.astimezone(UTC).isoformat(timespec="seconds")


class Problem(BaseModel):
    index: int
    field: str
    code: str
    limit: int | None = None


def in_past(moment: str) -> bool:
    return datetime.fromisoformat(moment) <= datetime.now(UTC)


def rights_of(clip: Clip) -> Rights | None:
    job = store.get_job(clip.job_id)
    return rights_store.get(job.source_id) if job else None


def attribution_for(rights: Rights | None, provider: str) -> str:
    """The attribution that has to be in the text, or nothing.

    Creative Commons always needs one, a permission only when that was agreed.
    """
    if rights is None or rights.basis == "own":
        return ""
    return clean(rights.attribution, PROVIDERS[provider])


def find_problems(request: PublishRequest, channels: list[RemoteChannel]) -> list[Problem]:
    problems = date_problems(request)
    dates_are_fine = not problems
    problems += content_problems(request, channels)

    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(request.items):
        clip = store.get_clip(item.clip_id)
        if clip is not None:
            problems += _export_problems(index, clip)
        # A date that cannot be used can also not be compared or stored.
        moment = request.moment(item) if dates_are_fine else None
        key = (item.clip_id, item.integration_id)
        if key in seen or _already_there(item, request, moment):
            problems.append(Problem(index=index, field="integration_id", code="duplicate"))
        seen.add(key)
    return problems


def date_problems(request: PublishRequest) -> list[Problem]:
    """What is wrong with the shared date, or with the dates that clips have themselves."""
    if request.mode == "now":
        return []
    planned = [(index, item.scheduled_at) for index, item in enumerate(request.items)]
    dates: list[tuple[int, datetime | None]] = [item for item in planned if item[1] is not None]
    if len(dates) < len(planned):
        dates.append((WHOLE_REQUEST, request.scheduled_at))
    problems = []
    for index, date in dates:
        code = _date_problem(date, request.mode)
        if code is not None:
            problems.append(Problem(index=index, field="scheduled_at", code=code))
    return problems


def _date_problem(date: datetime | None, mode: Mode) -> str | None:
    if date is None:
        return "date_required" if mode == "schedule" else None
    if date > datetime.now(UTC) + FARTHEST:
        return "date_too_far"
    if date <= datetime.now(UTC) and mode == "schedule":
        return "date_in_past"
    return None


def content_problems(request: PublishRequest, channels: list[RemoteChannel]) -> list[Problem]:
    """What is wrong with the clips, rights, channels, texts, and settings."""
    problems: list[Problem] = []
    by_id = {channel.id: channel for channel in channels}
    material_of_others = False

    for index, item in enumerate(request.items):

        def add(field: str, code: str, limit: int | None = None, index: int = index) -> None:
            problems.append(Problem(index=index, field=field, code=code, limit=limit))

        clip = store.get_clip(item.clip_id)
        rights = rights_of(clip) if clip else None
        if clip is None or clip.status not in ("kept", "exported"):
            add("clip_id", "clip_not_approved")
        if clip is not None and rights is None:
            add("clip_id", "rights_required")
        material_of_others = material_of_others or (rights is not None and rights.basis != "own")

        channel = by_id.get(item.integration_id)
        if channel is None or channel.disabled or channel.refreshNeeded:
            add("integration_id", "channel_disabled")
        elif channel.identifier not in PROVIDERS:
            add("integration_id", "channel_unsupported")
        else:
            _check_attribution(item, rights, channel.identifier, add)
            _check_texts(item, PROVIDERS[channel.identifier], add)
            for name in invalid_settings(channel.identifier, item.settings):
                add(f"settings.{name}", "setting_required")

    if material_of_others and not request.own_contribution.strip():
        problems.append(
            Problem(index=WHOLE_REQUEST, field="own_contribution", code="own_contribution_required")
        )
    return problems


def _export_problems(index: int, clip: Clip) -> list[Problem]:
    export = exports.current(clip)
    if export is None and not exports.can_render(clip):
        return [Problem(index=index, field="clip_id", code="not_exported")]
    if export is not None and export.size_bytes > MAX_UPLOAD_BYTES:
        limit = MAX_UPLOAD_BYTES
        return [Problem(index=index, field="clip_id", code="file_too_large", limit=limit)]
    return []


def _check_attribution(item: PublishItem, rights: Rights | None, provider: str, add: _Add) -> None:
    wanted = attribution_for(rights, provider)
    if not wanted:
        if rights is not None and rights.basis == "creative_commons":
            add("attribution", "attribution_required")
        return
    if wanted not in " ".join(item.content.split()):
        add("attribution", "attribution_required")
    for name, value in _WITHOUT_TEXT.items():
        if item.settings.get(name) == value:
            add(f"settings.{name}", "attribution_not_shown")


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


def _already_there(item: PublishItem, request: PublishRequest, moment: str | None) -> bool:
    """Catches a request that arrives twice, and a second try next to an open one."""
    for other in publish_store.list_for_clip(item.clip_id, item.integration_id):
        if other.id == request.replaces:
            continue
        if other.sending or other.error_code == "unknown_outcome":
            return True
        wanted = (request.mode, item.content, moment)
        same = (other.mode, other.content, other.scheduled_at) == wanted
        if same and other.status != "failed":
            return True
    return False
