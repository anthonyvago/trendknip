"""Which pauses can be cut out of a clip."""

from __future__ import annotations

import random
from collections.abc import Sequence

import pytest
from media_files import write_voice

from trendknip import paths
from trendknip.db.models import Clip, ClipEdit
from trendknip.pipeline import pauses
from trendknip.pipeline.pauses import Listen, Pause, find
from trendknip.pipeline.quiet import Span
from trendknip.pipeline.transcript import Transcript, Word


def words(*times: tuple[float, float]) -> list[Word]:
    return [Word(f"w{index}", start, end) for index, (start, end) in enumerate(times)]


def quiet_at(*silences: Span) -> Listen:
    """Hears silence at these moments, whatever the sound."""

    def listen(gaps: Sequence[Span]) -> list[list[Span]]:
        shared = [[(max(a, start), min(b, end)) for a, b in silences] for start, end in gaps]
        return [[(a, b) for a, b in found if b - a >= pauses.SHORT_S] for found in shared]

    return listen


def test_a_breath_stays_around_the_speech() -> None:
    found = find(words((0, 1), (3, 4)), quiet_at((1, 3)))

    assert found == [Pause(1.18, 2.88, word=1, long=True)]


@pytest.mark.parametrize(
    ("silence", "expected"),
    [(0.45, []), (0.5, [False]), (0.95, [False]), (1.0, [True])],
)
def test_strength(silence: float, expected: list[bool]) -> None:
    found = find(words((0, 1), (1 + silence, 4)), quiet_at((1, 1 + silence)))

    assert [pause.long for pause in found] == expected


def test_a_laugh_between_two_silences_stays() -> None:
    found = find(words((0, 1), (6, 7)), quiet_at((1, 2.5), (4, 6)))

    assert [(p.start_s, p.end_s, p.word) for p in found] == [(1.18, 2.38, 1), (4.18, 5.88, 1)]


def test_words_that_overlap() -> None:
    found = find(words((0, 5), (1, 2), (7, 8)), quiet_at((4.8, 7)))

    assert [(p.start_s, p.end_s) for p in found] == [(5.18, 6.88)]


def test_never_touches_a_word() -> None:
    choose = random.Random(5)
    total = 0
    for _ in range(300):
        now, spoken = 0.0, []
        for index in range(20):
            now += choose.uniform(0, 2)
            start = now
            now += choose.uniform(0.05, 0.8)
            spoken.append(Word(f"w{index}", start, now))
        found = find(spoken, lambda gaps: [[gap] for gap in gaps])
        total += len(found)
        for before, after in zip(found, found[1:], strict=False):
            assert before.end_s + 0.29 < after.start_s
        for pause in found:
            assert pause.duration_s > 0.19
            assert all(w.end + 0.17 < pause.start_s or w.start > pause.end_s + 0.11 for w in spoken)
            assert spoken[pause.word - 1].end < pause.start_s < spoken[pause.word].start
    assert total > 500


class TestOfAClip:
    @pytest.fixture(autouse=True)
    def analysis(self, trendknip_home) -> None:
        folder = paths.job_work_dir("job")
        spoken = words((0, 1), (3, 4), (4.7, 5), (7, 8), (10, 11))
        Transcript(words=spoken).save(folder / "transcript.json")
        write_voice(folder / "audio.wav", [(word.start, word.end) for word in spoken])

    def removed(self, *, first: int = 0, last: int = 4, job: str = "job", **edit) -> list[int]:
        clip = Clip("c", job, 0, 11, start_word=first, end_word=last)
        cuts = pauses.removed_from(clip, ClipEdit("c", **edit))
        by_start = {pause.start_s: pause.word for pause in pauses.of_job(job).pauses}
        return [by_start[cut.start_s] for cut in cuts]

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

    def test_the_pauses_outlive_the_sound(self) -> None:
        folder = paths.job_work_dir("job")
        found = pauses.of_job("job")
        assert len(found.pauses) == 4

        (folder / "audio.wav").unlink()
        pauses._load.cache_clear()
        assert pauses.of_job("job") == found

    @pytest.mark.parametrize("sound", [None, b"", b"RIFF, but not really"])
    def test_without_sound_everything_stays(self, sound: bytes | None) -> None:
        audio = paths.job_work_dir("job") / "audio.wav"
        good = audio.read_bytes()
        audio.unlink()
        if sound is not None:
            audio.write_bytes(sound)
        assert pauses.of_job("job") == pauses.Found()

        audio.write_bytes(good)
        assert len(pauses.of_job("job").pauses) == 4

    @pytest.mark.parametrize("content", ["{broken", "[]", '{"made_from": [1, 0], "pauses": []}'])
    def test_an_old_or_damaged_list_is_made_again(self, content: str) -> None:
        pauses.of_job("job")
        (paths.job_work_dir("job") / "pauses.json").write_text(content)
        pauses._load.cache_clear()

        assert len(pauses.of_job("job").pauses) == 4
