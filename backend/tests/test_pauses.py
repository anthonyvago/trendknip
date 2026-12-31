"""Which pauses can be cut out of a clip."""

from __future__ import annotations

import json
import random

import pytest

from trendknip import paths
from trendknip.db.models import Clip, ClipEdit
from trendknip.pipeline import pauses
from trendknip.pipeline.pauses import Pause, find
from trendknip.pipeline.prepare import Silence
from trendknip.pipeline.transcript import Transcript, Word


def words(*times: tuple[float, float]) -> list[Word]:
    return [Word(f"w{index}", start, end) for index, (start, end) in enumerate(times)]


def test_a_breath_stays_around_the_speech() -> None:
    found = find(words((0, 1), (3, 4)), [Silence(1.0, 3.0)])

    assert found == [Pause(1.18, 2.88, word=1, long=True)]


@pytest.mark.parametrize(
    ("silence", "expected"),
    [(0.45, []), (0.5, [False]), (0.95, [False]), (1.0, [True])],
)
def test_strength(silence: float, expected: list[bool]) -> None:
    found = find(words((0, 1), (1 + silence, 4)), [Silence(1.0, 1 + silence)])

    assert [pause.long for pause in found] == expected


def test_both_have_to_agree() -> None:
    # Laughter or music in the gap: no silence there.
    assert find(words((0, 1), (3, 4)), []) == []
    # A quiet end of a word: no gap there.
    assert find(words((0, 2.9), (3, 5)), [Silence(1.5, 3.0)]) == []
    # Only the part they share.
    (pause,) = find(words((0, 2), (4, 5)), [Silence(1.7, 3.2)])
    assert (pause.start_s, pause.end_s) == (2.18, 3.08)


def test_a_laugh_between_two_silences_stays() -> None:
    found = find(words((0, 1), (6, 7)), [Silence(1.0, 2.5), Silence(4.0, 6.0)])

    assert [(p.start_s, p.end_s, p.word) for p in found] == [(1.18, 2.38, 1), (4.18, 5.88, 1)]


def test_words_that_overlap() -> None:
    found = find(words((0, 5), (1, 2), (7, 8)), [Silence(4.8, 7.0)])

    assert [(p.start_s, p.end_s) for p in found] == [(5.18, 6.88)]


def test_a_recording_that_is_too_soft_is_left_alone() -> None:
    assert find(words((0, 1), (3, 4)), [Silence(0.0, 4.0)]) == []


def test_never_touches_a_word() -> None:
    choose = random.Random(5)
    total = 0
    for _ in range(300):
        now, spoken, quiet = 0.0, [], []
        for index in range(20):
            now += choose.uniform(0, 2)
            start = now
            now += choose.uniform(0.05, 0.8)
            spoken.append(Word(f"w{index}", start, now))
        now = 0.0
        while now < spoken[-1].end:
            start = now + choose.uniform(0, 2)
            now = start + choose.uniform(0.2, 2)
            quiet.append(Silence(start, now))
        found = find(spoken, quiet)
        total += len(found)
        for before, after in zip(found, found[1:], strict=False):
            assert before.end_s + 0.29 < after.start_s
        for pause in found:
            assert pause.duration_s > 0.19
            assert all(w.end + 0.17 < pause.start_s or w.start > pause.end_s + 0.11 for w in spoken)
            assert any(s.start < pause.start_s and pause.end_s < s.end for s in quiet)
            assert spoken[pause.word - 1].end < pause.start_s < spoken[pause.word].start
    assert total > 500


class TestOfAClip:
    @pytest.fixture(autouse=True)
    def analysis(self, trendknip_home) -> None:
        folder = paths.job_work_dir("job")
        spoken = words((0, 1), (3, 4), (4.7, 5), (7, 8), (10, 11))
        Transcript(words=spoken).save(folder / "transcript.json")
        quiet = [(1, 3), (4, 4.7), (5, 7), (8, 10)]
        raw = [{"start": start, "end": end} for start, end in quiet]
        (folder / "silences.json").write_text(json.dumps(raw))

    def removed(self, *, first: int = 0, last: int = 4, job: str = "job", **edit) -> list[int]:
        clip = Clip("c", job, 0, 11, start_word=first, end_word=last)
        return [p.word for p in pauses.removed_from(clip, ClipEdit("c", **edit))]

    def test_strengths(self) -> None:
        assert self.removed() == []
        assert self.removed(pauses="long") == [1, 3, 4]
        assert self.removed(pauses="all") == [1, 2, 3, 4]

    def test_one_can_stay(self) -> None:
        assert self.removed(pauses="all", kept_pauses=[1, 3]) == [2, 4]

    def test_only_between_the_words_of_the_clip(self) -> None:
        assert self.removed(pauses="all", first=1, last=3) == [2, 3]

    def test_length(self) -> None:
        clip = Clip("c", "job", 0, 11, start_word=0, end_word=4)

        assert pauses.timeline_of(clip, ClipEdit("c")).duration_s == 11
        long = pauses.timeline_of(clip, ClipEdit("c", pauses="long"))
        assert long.duration_s == pytest.approx(11 - 3 * 1.7)

    def test_without_an_analysis(self) -> None:
        assert self.removed(pauses="all", job="gone") == []
