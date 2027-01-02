"""Which pauses can be cut out of a clip."""

from __future__ import annotations

import json
import os
import random
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from media_files import write_voice

from trendknip import paths
from trendknip.db import store
from trendknip.db.models import Clip, ClipEdit, Export, Job, Source
from trendknip.jobs.exports import is_current
from trendknip.pipeline import pauses, quiet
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
    def analysis(self, initialised_db: int) -> None:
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


class TestAfterAnUpdate:
    """A clip that was finished with version 0.1.0 stays as it is."""

    #: Written by version 0.1.0 for the sound below, apart from the time of the transcript.
    BY_010 = (
        '{"made_from": [2, %d], "pauses": ['
        '{"start_s": 1.18, "end_s": 2.88, "word": 1, "long": true}, '
        '{"start_s": 4.18, "end_s": 4.58, "word": 2, "long": false}, '
        '{"start_s": 5.18, "end_s": 6.88, "word": 3, "long": true}, '
        '{"start_s": 8.18, "end_s": 9.88, "word": 4, "long": true}]}'
    )
    SPOKEN = ((0, 1), (3, 4), (4.7, 5), (7, 8), (10, 11))

    @pytest.fixture
    def folder(self, initialised_db: int) -> Path:
        folder = paths.job_work_dir("job")
        spoken = [Word(text, *at) for text, at in zip("a b uh c d".split(), self.SPOKEN)]  # noqa: B905, SIM905
        Transcript(words=spoken).save(folder / "transcript.json")
        changed = (folder / "transcript.json").stat().st_mtime_ns
        (folder / "pauses.json").write_text(self.BY_010 % changed)
        write_voice(folder / "audio.wav", self.SPOKEN)
        return folder

    @staticmethod
    def again() -> pauses.Found:
        """As after a restart."""
        pauses._load.cache_clear()
        return pauses.of_job("job")

    def test_without_the_sound_the_pauses_stay(self, folder: Path) -> None:
        (folder / "audio.wav").unlink()
        before = (folder / "pauses.json").read_bytes()

        found = self.again()

        assert [pause.word for pause in found.pauses] == [1, 2, 3, 4]
        assert found.fillers == ()
        assert (folder / "pauses.json").read_bytes() == before

    def test_with_the_sound_only_the_fillers_are_looked_for(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def never(*_: object, **__: object) -> None:
            raise AssertionError("the pauses were measured again")

        monkeypatch.setattr(quiet, "find", never)
        found = self.again()

        assert [pause.word for pause in found.pauses] == [1, 2, 3, 4]
        assert [filler.word for filler in found.fillers] == [2]
        # Both stay when the sound goes after that.
        (folder / "audio.wav").unlink()
        assert self.again() == found
        # An older version of the app can still read it.
        content = json.loads((folder / "pauses.json").read_text())
        assert content["made_from"][0] == pauses.VERSION

    def test_new_rules_never_drop_what_cannot_be_measured_again(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        found = self.again()
        monkeypatch.setattr(pauses, "VERSION", 9)
        monkeypatch.setattr(pauses, "SAME_PAUSES", (9,))
        monkeypatch.setattr(pauses, "FILLERS_VERSION", 9)
        sound = (folder / "audio.wav").read_bytes()
        for broken in (None, b"", b"RIFF", sound[: len(sound) // 4]):
            (folder / "audio.wav").unlink(missing_ok=True)
            if broken is not None:
                (folder / "audio.wav").write_bytes(broken)
            assert self.again() == found

        # With the sound it is measured by the new rules, and written down.
        (folder / "audio.wav").write_bytes(sound)
        assert self.again() == found
        assert json.loads((folder / "pauses.json").read_text())["made_from"][0] == 9

    def test_a_transcript_with_another_time(self, folder: Path) -> None:
        """A restored backup gives files a new time. Another text does not fit."""
        (folder / "audio.wav").unlink()
        os.utime(folder / "transcript.json", ns=(1, 1))
        assert len(self.again().pauses) == 4

        Transcript(words=words((0, 1), (1, 2), (2, 3))).save(folder / "transcript.json")
        assert self.again() == pauses.Found()

    def test_a_full_disk_changes_no_clip(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def full(*_: object) -> None:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(pauses.files, "write_text", full)
        found = self.again()
        assert (len(found.pauses), len(found.fillers)) == (4, 1)

    def test_a_video_that_comes_back_is_heard_again(self, folder: Path, tmp_path: Path) -> None:
        video = tmp_path / "video.wav"
        (folder / "audio.wav").rename(video)
        (folder / "pauses.json").unlink()
        source = Source(id="s", type="upload", path=str(video), file_state="removed")
        store.create_source(source)
        store.create_job(Job(id="job", source_id="s", status="done"))
        assert self.again() == pauses.Found()

        store.update_source(replace(source, file_state="present"))
        found = pauses.of_job("job")
        assert (len(found.pauses), len(found.fillers)) == (4, 1)

    def test_an_export_stays_current(self, folder: Path) -> None:
        clip = Clip("c", "job", 0, 11, start_word=0, end_word=4, clear_captions=False)
        edit = ClipEdit("c", pauses="all")
        # Made by version 0.1.0 with these cuts.
        old = "720290c71387704d4d20a6f48f3e8ceef6f970fd3c3fa09c35de6aa6ce2c3e1a"
        exported = Export(id="e", clip_id="c", path="/x.mp4", fingerprint=old)
        (folder / "audio.wav").unlink()

        self.again()
        assert is_current(exported, clip, edit)
        assert pauses.timeline_of(clip, edit).duration_s == pytest.approx(5.5)
