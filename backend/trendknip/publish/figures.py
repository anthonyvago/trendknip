"""The clips that can have figures, and what they were like when they were published."""

from __future__ import annotations

from dataclasses import dataclass

from ..db import publish_store, results_store, store
from ..db.models import Clip
from ..db.results_store import Figures, Traits
from ..pipeline import editing, pauses
from ..pipeline.transcript import Transcript
from .errors import PublishError
from .learning import Comparison, compare

#: For a clip that the user uploaded without Postiz.
BY_HAND = ""


@dataclass(frozen=True)
class Row:
    clip_id: str
    channel_id: str
    clip_title: str
    source_title: str
    #: None for a clip that was uploaded by hand: the app does not know when.
    published_at: str | None
    remote_url: str | None
    figures: Figures | None


@dataclass(frozen=True)
class ChannelResults:
    channel_id: str
    channel_name: str
    rows: list[Row]
    comparisons: list[Comparison]


def overview() -> list[ChannelResults]:
    """Per YouTube channel the clips that are online, and those exported by hand."""
    results = results_store.list_all()
    figures = {(r.clip_id, r.channel_id): r.figures for r in results}
    names: dict[str, str] = {}
    rows: dict[str, dict[str, Row]] = {}
    sent = set()

    for publication in publish_store.list_all():
        clip = store.get_clip(publication.clip_id)
        if publication.provider != "youtube" or publication.status != "published" or clip is None:
            continue
        channel = publication.integration_id
        sent.add(clip.id)
        names[channel] = publication.channel_name
        moment = publication.scheduled_at or publication.created_at
        # Published more than once: the figures are about the latest.
        rows.setdefault(channel, {})[clip.id] = _row(
            clip, channel, figures, moment, publication.remote_url
        )

    for job in store.list_jobs():
        for clip in store.list_clips(job.id):
            filled_in = (clip.id, BY_HAND) in figures
            if filled_in or (clip.status == "exported" and clip.id not in sent):
                rows.setdefault(BY_HAND, {})[clip.id] = _row(clip, BY_HAND, figures, None, None)

    return [
        ChannelResults(
            channel,
            names.get(channel, ""),
            list(clips.values()),
            compare([r for r in results if r.channel_id == channel]),
        )
        for channel, clips in rows.items()
    ]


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
    else:
        results_store.save(clip_id, channel_id, figures, traits_of(clip))


def traits_of(clip: Clip) -> Traits:
    edit = editing.edit_for(clip, store.get_job(clip.job_id))
    return Traits(
        opens_with_question=_opens_with_question(clip),
        duration_s=round(pauses.timeline_of(clip, edit).duration_s, 1),
        without_pauses=edit.pauses != "keep",
        text_on_screen=edit.title_card.show != "never",
        score=clip.score,
    )


def _opens_with_question(clip: Clip) -> bool:
    file = editing.transcript_file(clip.job_id)
    if not file.is_file():
        return clip.hook.rstrip().endswith("?")
    words = Transcript.load(file).words[clip.start_word : clip.end_word + 1]
    end = next((word for word in words if word.ends_sentence), None)
    return end is not None and end.text.strip().rstrip("\"')\u201d\u2019").endswith("?")
