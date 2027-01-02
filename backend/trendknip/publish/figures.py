"""The clips that can have figures, and what they were like in the export people saw."""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..db import publish_store, results_store, store
from ..db.models import Clip, Export, Traits
from ..db.publish_store import Publication
from ..db.results_store import Figures, Result
from ..jobs import exports
from ..jobs.traits import of_export, score_of
from ..pipeline import editing
from .by_hand import BY_HAND
from .errors import PublishError
from .learning import Comparison, compare, filled


@dataclass(frozen=True)
class Row:
    clip_id: str
    channel_id: str
    clip_title: str
    source_title: str
    #: None when the user did not say that they posted it.
    published_at: str | None
    remote_url: str | None
    figures: Figures | None


@dataclass(frozen=True)
class ChannelResults:
    channel_id: str
    channel_name: str
    rows: list[Row]
    #: Clips with a percentage, so clips that count for a comparison.
    filled: int
    comparisons: list[Comparison]


def overview() -> list[ChannelResults]:
    """Per YouTube channel the clips that are online, and those exported by hand."""
    results = results_store.list_all()
    figures = {(r.clip_id, r.channel_id): r.figures for r in results}
    names: dict[str, str] = {}
    rows: dict[str, dict[str, Row]] = {}
    sent = set()

    for publication in _published():
        clip = store.get_clip(publication.clip_id)
        if clip is None:
            continue
        channel = publication.integration_id
        sent.add(clip.id)
        if channel != BY_HAND:
            names[channel] = publication.channel_name
        moment = publication.scheduled_at or publication.created_at
        # Published more than once: the figures are about the latest.
        rows.setdefault(channel, {})[clip.id] = _row(
            clip, channel, figures, moment, publication.remote_url
        )

    for job in store.list_jobs():
        for clip in store.list_clips(job.id):
            if clip.id in rows.get(BY_HAND, {}):
                continue
            filled_in = (clip.id, BY_HAND) in figures
            if filled_in or (clip.status == "exported" and clip.id not in sent):
                rows.setdefault(BY_HAND, {})[clip.id] = _row(clip, BY_HAND, figures, None, None)

    return [
        _channel(channel, names.get(channel, ""), clips, results) for channel, clips in rows.items()
    ]


def _channel(
    channel: str, name: str, clips: dict[str, Row], results: list[Result]
) -> ChannelResults:
    own = [result for result in results if result.channel_id == channel]
    return ChannelResults(channel, name, list(clips.values()), filled(own), compare(own))


def _row(
    clip: Clip,
    channel: str,
    figures: dict[tuple[str, str], Figures],
    published_at: str | None,
    remote_url: str | None,
) -> Row:
    job = store.get_job(clip.job_id)
    source = store.get_source(job.source_id) if job else None
    title = source.title if source else ""
    known = figures.get((clip.id, channel))
    return Row(clip.id, channel, clip.title, title, published_at, remote_url, known)


def save(clip_id: str, channel_id: str, figures: Figures) -> None:
    clip = store.get_clip(clip_id)
    if clip is None:
        raise PublishError("not_found", "There is no such clip.")
    if figures == Figures():
        results_store.delete(clip_id, channel_id)
        return
    published = _published_export(clip_id, channel_id)
    export = published
    if published is None and channel_id == BY_HAND:
        # The user did not say when they uploaded it, so the app takes the latest.
        export = next(iter(store.list_exports(clip_id)), None)
    results_store.save(
        clip_id,
        channel_id,
        figures,
        _traits_of(clip, export),
        # Posted again since: the figures are about the new post.
        new_traits=published is not None,
    )


def _published() -> list[Publication]:
    """What is online on YouTube, the latest last."""
    return [
        publication
        for publication in publish_store.list_all()
        if publication.provider == "youtube" and publication.status == "published"
    ]


def _published_export(clip_id: str, channel_id: str) -> Export | None:
    ids = [
        publication.export_id
        for publication in _published()
        if (publication.clip_id, publication.integration_id) == (clip_id, channel_id)
    ]
    return store.get_export(ids[-1]) if ids else None


def _traits_of(clip: Clip, export: Export | None) -> Traits:
    """What people saw, which need not be the clip as it is now."""
    # The score belongs to what the app found, so later changes do not matter.
    traits = Traits(score=score_of(clip))
    if export is None:
        return traits
    if export.traits:
        traits = export.traits
    else:
        # An export from before the app kept this. If the clip did not change since, its
        # traits are still certain.
        edit = editing.edit_for(clip, store.get_job(clip.job_id))
        if exports.is_current(export, clip, edit):
            branding = exports.branding_for(clip, edit, exports.Look.now())
            traits = of_export(clip, edit, branding)
    return replace(traits, made_at=export.created_at)
