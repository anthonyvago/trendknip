"""Highlight detection — transcript in, ranked clips out.

The transcript is cut into overlapping windows so that long videos fit inside
small context windows, each window is scored by the configured provider, and the
resulting candidates are merged, deduplicated, boundary-refined, and ranked.

Overlap matters: a clip straddling a window edge would otherwise be seen only in
halves by both windows and proposed by neither. The overlap costs tokens and
buys back the clips that live on the seams.
"""

from __future__ import annotations

import asyncio
import logging
import time
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import accumulate, pairwise
from pathlib import Path

from .. import files
from ..db.models import Clip, new_id
from ..providers import (
    ClipCandidate,
    DetectionConfig,
    LLMProvider,
    ProviderError,
    TranscriptWindow,
    limits,
)
from ..providers.base import MIN_AI_SCORE as MIN_SCORE
from ..providers.base import ClipCandidates, without_tags
from . import boundaries, texts
from .language import Sentence, plain, sentences, vocabulary
from .prepare import Silence
from .transcript import Transcript

log = logging.getLogger(__name__)

#: Seconds of speech that two neighbouring windows share, at the least.
MIN_OVERLAP_S = 60

#: The most a word and the silence after it count for in the length of a window.
#: Long silences cost the provider nothing, so they should not use up a window.
MAX_STEP_S = 5.0

#: Longer videos get longer windows instead of more requests.
MAX_WINDOWS = 60

#: Words that say what the video is about, and how often they have to come back for that.
MAX_SUBJECTS = 12
MIN_MENTIONS = 4

#: The longest line with one number, for speech without punctuation.
MAX_LINE_WORDS = 30

#: Two candidates covering this much of the same words are the same clip.
DEDUPE_IOU = 0.4

#: How often somebody who waits hears that the AI is still busy.
TELL_EVERY_S = 3.0

#: Errors that say something about one window only. After any other error the next
#: window would fail too.
_WINDOW_CODES = frozenset({"ai_refused", "ai_bad_answer"})


def build_windows(
    transcript: Transcript, *, window_s: float, overlap_s: float, by_line: bool = False
) -> list[TranscriptWindow]:
    """Split a transcript into overlapping windows.

    Every span of at most ``overlap_s`` seconds lies in one window as a whole.
    """
    words = transcript.words
    if not words:
        return []

    # The time line without long silences.
    positions = list(
        accumulate(
            (min(after.start - before.start, MAX_STEP_S) for before, after in pairwise(words)),
            initial=0.0,
        )
    )
    step_s = max(window_s - overlap_s, overlap_s, MAX_STEP_S + positions[-1] / (MAX_WINDOWS - 1))
    window_s = overlap_s + step_s

    subjects = _subjects(transcript)
    lines = _lines(transcript) if by_line else []
    windows: list[TranscriptWindow] = []
    first = 0
    while True:
        last = bisect_right(positions, positions[first] + window_s) - 1
        windows.append(_make_window(transcript, first, last, subjects, lines))
        if last == len(words) - 1:
            return windows
        first = bisect_left(positions, positions[last] - overlap_s)


def _make_window(
    transcript: Transcript, first: int, last: int, subjects: list[str], lines: list[int]
) -> TranscriptWindow:
    if lines:
        lines = [first, *(index for index in lines if first < index <= last)]
    start_s, end_s = transcript.time_range(first, last)
    words = transcript.slice(first, last)
    speakers = sorted({w.speaker for w in words if w.speaker})
    return TranscriptWindow(
        text=(
            render_lines(transcript, lines, last)
            if lines
            else render_window_text(transcript, first, last)
        ),
        first_word=first,
        last_word=last,
        duration_s=end_s - start_s,
        speakers=speakers,
        words=[word.text for word in words],
        subjects=subjects,
        lines=lines,
        language=transcript.language[:2].lower(),
    )


def _lines(transcript: Transcript) -> list[int]:
    """The first word of every sentence, and more in a long one."""
    return [
        index
        for sentence in sentences(transcript)
        for index in range(sentence.first, sentence.last + 1, MAX_LINE_WORDS)
    ]


def _subjects(transcript: Transcript) -> list[str]:
    """The words that come back most, so an AI knows what the whole video is about."""
    known = vocabulary(transcript.language)
    said = Counter(
        word
        for text in transcript.words
        if len(word := plain(text.text)) > 4 and word not in known.common
    )
    return [word for word, count in said.most_common(MAX_SUBJECTS) if count >= MIN_MENTIONS]


def render_window_text(transcript: Transcript, first: int, last: int) -> str:
    """Render words as ``[index]word`` so the model can cite exact positions.

    Tagging every word is verbose, but it's the reason the model can't
    miscount — it never has to derive an index, only copy one.
    """
    parts: list[str] = []
    current_speaker: str | None = None

    for index in range(first, min(last + 1, len(transcript.words))):
        word = transcript.words[index]
        if word.speaker and word.speaker != current_speaker:
            current_speaker = word.speaker
            parts.append(f"\n<{word.speaker}>")
        parts.append(f"[{index}]{without_tags(word.text)}")

    return " ".join(parts).strip()


def render_lines(transcript: Transcript, lines: list[int], last: int) -> str:
    """Render ``[index]`` once per sentence, for a model that has to do the work slowly.

    A number costs about as much as two words. The quotes in the answer say exactly which
    word is meant.
    """
    rendered = []
    speaker: str | None = None
    for first, following in pairwise([*lines, last + 1]):
        words = transcript.words[first:following]
        if words[0].speaker and words[0].speaker != speaker:
            speaker = words[0].speaker
            rendered.append(f"<{speaker}>")
        rendered.append(f"[{first}] " + " ".join(without_tags(word.text) for word in words))
    return "\n".join(rendered)


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------


@dataclass
class Thinking:
    """What an AI is busy with, for somebody who waits."""

    part: int
    parts: int
    #: How long this part takes so far.
    seconds: float
    #: How far this part probably is, never quite finished.
    share: float
    #: For all parts together. None until one part shows how long that takes.
    seconds_left: float | None


class _Clock:
    """Times the questions, to tell something during the long ones."""

    def __init__(self, parts: int, to_ask: int, at_once: int) -> None:
        self._parts = parts
        self._to_ask = to_ask
        self._at_once = at_once
        self._asking: dict[int, float] = {}
        self._took: list[float] = []

    def start(self, window: int) -> None:
        self._asking[window] = time.monotonic()

    def stop(self, window: int, *, answered: bool) -> None:
        took = time.monotonic() - self._asking.pop(window)
        self._to_ask -= 1
        if answered:
            self._took.append(took)

    def thinking(self, completed: int) -> Thinking | None:
        if not self._asking:
            return None
        seconds = time.monotonic() - min(self._asking.values())
        left, share = None, 0.0
        if self._took:
            usual = sum(self._took) / len(self._took)
            # A question that takes longer than usual is still not finished.
            busy = max(usual - seconds, usual * 0.1)
            share = min(seconds / usual, 0.9) if usual else 0.0
            left = (self._to_ask - len(self._asking)) * usual / self._at_once + busy
        return Thinking(min(completed + 1, self._parts), self._parts, seconds, share, left)


async def detect(
    transcript: Transcript,
    provider: LLMProvider,
    config: DetectionConfig,
    *,
    results: Path,
    on_progress: Callable[[float], None],
    on_thinking: Callable[[Thinking], None] = lambda _: None,
) -> list[ClipCandidate]:
    """Ask the provider for candidates across the whole transcript.

    The answer for every window is kept in the folder ``results``, so another
    attempt only asks, and pays, for the windows that are missing.
    """
    overlap_s = max(MIN_OVERLAP_S, config.max_duration_s)
    windows = build_windows(
        transcript, window_s=provider.window_s, overlap_s=overlap_s, by_line=provider.by_line
    )
    log.info("Detecting highlights across %d window(s) with %s.", len(windows), provider.name)

    candidates: list[ClipCandidate] = []
    errors: list[ProviderError] = []
    fatal: list[ProviderError] = []
    completed = 0
    files_of = [
        [results / f"{name}.json" for name in provider.request_ids(window, config)]
        for window in windows
    ]
    known = [next(filter(None, map(_load_answer, stored)), None) for stored in files_of]
    clock = _Clock(len(windows), known.count(None), provider.concurrency)

    async def run_window(number: int, window: TranscriptWindow) -> None:
        nonlocal completed
        # Shared with other projects that use the same service.
        async with limits.slot(provider.address, provider.concurrency):
            if fatal:
                return
            found = known[number]
            if found is None:
                clock.start(number)
                try:
                    found = ClipCandidates(clips=await provider.detect_highlights(window, config))
                except ProviderError as exc:
                    log.warning(
                        "Words %d-%d failed: %s", window.first_word, window.last_word, exc.code
                    )
                    (errors if exc.code in _WINDOW_CODES else fatal).append(exc)
                    return
                finally:
                    clock.stop(number, answered=found is not None)
                files.write_text(files_of[number][0], found.model_dump_json())
        candidates.extend(found.clips)
        completed += 1
        on_progress(completed / len(windows))

    async def tell() -> None:
        while True:
            if thinking := clock.thinking(completed):
                on_thinking(thinking)
            await asyncio.sleep(TELL_EVERY_S)

    telling = asyncio.create_task(tell())
    try:
        await asyncio.gather(*(run_window(*numbered) for numbered in enumerate(windows)))
    finally:
        telling.cancel()

    if fatal:
        raise fatal[0]
    if errors and not candidates:
        raise errors[0]
    log.info("%d candidates, %d failed window(s).", len(candidates), len(errors))
    return candidates


def _load_answer(file: Path) -> ClipCandidates | None:
    """Not a list, because an empty answer is an answer too."""
    try:
        return ClipCandidates.model_validate_json(file.read_bytes())
    except (OSError, ValueError):
        return None


def build_clips(
    transcript: Transcript,
    candidates: list[ClipCandidate],
    config: DetectionConfig,
    *,
    job_id: str,
    provider: str,
    duration_s: float,
    silences: list[Silence] | None = None,
) -> list[Clip]:
    """Deduplicate, refine, rank, and truncate raw candidates into clips."""
    found = sentences(transcript)
    clips: list[Clip] = []
    for candidate in dedupe([c for c in candidates if c.score >= MIN_SCORE]):
        boundary = boundaries.refine(
            transcript,
            _without_warming_up(found, candidate),
            candidate.end_word_index,
            silences=silences or [],
            min_duration_s=config.min_duration_s,
            max_duration_s=config.max_duration_s,
            media_duration_s=duration_s,
        )
        if boundary is None:
            log.debug(
                "Dropped candidate %d-%d: it does not fit the length with its own ending.",
                candidate.start_word_index,
                candidate.end_word_index,
            )
            continue

        inside = [
            s for s in found if s.last >= boundary.start_word and s.first <= boundary.end_word
        ]
        written = texts.checked(
            texts.Texts(
                candidate.titles,
                candidate.opening_text,
                candidate.description,
                candidate.hashtags,
            ),
            inside,
        )
        clips.append(
            Clip(
                id=new_id(),
                job_id=job_id,
                start_s=boundary.start_s,
                end_s=boundary.end_s,
                start_word=boundary.start_word,
                end_word=boundary.end_word,
                title=written.titles[0],
                titles=written.titles,
                hook=inside[0].text,
                opening_text=written.opening_text,
                description=written.description,
                hashtags=written.hashtags,
                payoff_word=boundary.end_word,
                score=candidate.score,
                reason=candidate.reason,
                provider=provider,
            )
        )

    # Refinement can move edges enough that two survivors now overlap.
    clips = _dedupe_clips(clips)
    clips.sort(key=lambda c: c.score, reverse=True)
    clips = clips[: config.max_clips]

    for rank, clip in enumerate(clips, start=1):
        clip.rank = rank

    log.info("Produced %d final clips.", len(clips))
    return clips


def _without_warming_up(found: list[Sentence], candidate: ClipCandidate) -> int:
    """Skip sentences at the start that say nothing, such as a greeting."""
    for sentence in found:
        if sentence.last < candidate.start_word_index:
            continue
        if sentence.last >= candidate.end_word_index:
            break
        if not sentence.says_nothing:
            return max(sentence.first, candidate.start_word_index)
    return candidate.start_word_index


def dedupe(
    candidates: list[ClipCandidate], *, iou_threshold: float = DEDUPE_IOU
) -> list[ClipCandidate]:
    """Greedily keep the highest-scoring candidate from each overlapping cluster.

    Overlapping windows mean the same moment is often proposed two or three
    times, sometimes with slightly different edges. Highest score wins.
    """
    ordered = sorted(candidates, key=lambda c: c.score, reverse=True)
    kept: list[ClipCandidate] = []

    for candidate in ordered:
        if any(
            _iou(
                candidate.start_word_index,
                candidate.end_word_index,
                existing.start_word_index,
                existing.end_word_index,
            )
            > iou_threshold
            for existing in kept
        ):
            continue
        kept.append(candidate)

    return kept


def _dedupe_clips(clips: list[Clip], *, iou_threshold: float = DEDUPE_IOU) -> list[Clip]:
    ordered = sorted(clips, key=lambda c: c.score, reverse=True)
    kept: list[Clip] = []
    for clip in ordered:
        if any(
            _iou(clip.start_word, clip.end_word, other.start_word, other.end_word) > iou_threshold
            for other in kept
        ):
            continue
        kept.append(clip)
    return kept


def _iou(a_start: int, a_end: int, b_start: int, b_end: int) -> float:
    """Intersection over union of two inclusive index ranges."""
    intersection = max(0, min(a_end, b_end) - max(a_start, b_start) + 1)
    if intersection == 0:
        return 0.0
    union = (a_end - a_start + 1) + (b_end - b_start + 1) - intersection
    return intersection / union if union else 0.0
