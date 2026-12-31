"""Which filler words can be cut out, and how cleanly."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import write_voice

from trendknip import paths
from trendknip.db import store
from trendknip.db.models import Clip, ClipEdit, Job, Source
from trendknip.pipeline import fillers, pauses, quiet
from trendknip.pipeline.timeline import Cut
from trendknip.pipeline.transcript import Transcript, Word


def runs(text: str, language: str = "en") -> list[str]:
    words = [Word(word, index, index + 1) for index, word in enumerate(text.split())]
    found = fillers.candidates(words, language)
    return [" ".join(word.text for word in words[a : b + 1]) for a, b in found]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("So, um, the first thing", ["um,"]),
        ("Dus eh, ehm, het eerste", ["eh, ehm,"]),
        ("Then I, I thought", ["I,"]),
        ("then I I I thought", ["I I"]),
        ("maar en, en toen", ["en,"]),
        ("but we, um, we stopped", ["we, um,"]),
        # At an edge there is nothing on the other side.
        ("Um, so it was, uh", []),
        # Meant, or simply right.
        ("Nice, eh? he said", []),
        ("Ik zeg ja ja en nee nee tegen heel heel veel", []),
        ("I know that that is had had wrong", []),
        ("als je je best doet", []),
        ("This is who I. I am new", []),
        ("the umbrella of her human", []),
    ],
)
def test_candidates(text: str, expected: list[str]) -> None:
    assert runs(text) == expected


def test_only_in_languages_it_knows() -> None:
    assert runs("wir gehen um um neun", "de") == []


#: "um" at 1.3 with silence around it, and at 3.0 stuck to the words next to it.
SPOKEN = [(0.2, 1.0), (1.3, 1.6), (1.9, 2.9), (2.9, 3.2), (3.2, 4.0), (4.6, 5.0)]
TEXTS = ["So", "um,", "this", "um,", "goes", "on."]
WORDS = [Word(text, *times) for text, times in zip(TEXTS, SPOKEN, strict=True)]


def test_only_where_the_sound_drops(tmp_path: Path) -> None:
    file = tmp_path / "sound.wav"
    write_voice(file, SPOKEN)
    with quiet.Recording(file) as recording:
        (found,) = fillers.find(WORDS, fillers.candidates(WORDS, "en"), recording)

    assert (found.word, found.last_word, found.text) == (1, 1, "um")
    # A breath stays on both sides.
    assert (found.start_s, found.end_s) == pytest.approx((1.18, 1.78), abs=0.011)


@pytest.mark.parametrize("shift", np.arange(-0.12, 0.13, 0.04))
def test_wrong_times_never_cut_into_a_sound(shift: float, tmp_path: Path) -> None:
    file = tmp_path / "sound.wav"
    write_voice(file, SPOKEN)
    words = [Word(w.text, w.start + shift, w.end + shift) for w in WORDS]
    with quiet.Recording(file) as recording:
        found = fillers.find(words, fillers.candidates(words, "en"), recording)

    for filler in found:
        assert 1.0 < filler.start_s < 1.3
        assert 1.6 < filler.end_s < 1.9


def test_cuts_that_overlap_become_one() -> None:
    cuts = [Cut(4, 5), Cut(1, 2), Cut(1.5, 3), Cut(3.02, 3.5)]

    assert pauses.joined(cuts) == [Cut(1, 3.5), Cut(4, 5)]


class TestInAClip:
    CLIP = Clip("c", "job", 0, 5, start_word=0, end_word=5)

    @pytest.fixture(autouse=True)
    def analysis(self, trendknip_home: Path) -> None:
        folder = paths.job_work_dir("job")
        Transcript(words=WORDS, language="en").save(folder / "transcript.json")
        write_voice(folder / "audio.wav", SPOKEN)

    def shown(self, edit: ClipEdit) -> str:
        transcript = Transcript(words=WORDS)
        return " ".join(word.text for word in pauses.words_of(transcript, self.CLIP, edit))

    def test_off_by_default(self) -> None:
        assert pauses.removed_from(self.CLIP, ClipEdit("c")) == []
        assert self.shown(ClipEdit("c")) == " ".join(TEXTS)

    def test_the_word_goes_from_sound_and_captions(self) -> None:
        edit = ClipEdit("c", cut_fillers=True)

        assert pauses.timeline_of(self.CLIP, edit).duration_s == pytest.approx(4.4, abs=0.02)
        assert self.shown(edit) == "So this um, goes on."

    def test_one_can_stay(self) -> None:
        edit = ClipEdit("c", cut_fillers=True, kept_fillers=[1])

        assert pauses.removed_from(self.CLIP, edit) == []
        assert self.shown(edit) == " ".join(TEXTS)

    def test_in_the_interface(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with make_client() as client:
            assert isinstance(client, TestClient)
            source = store.create_source(Source(id="s", type="upload", path="a.mp4", duration_s=6))
            store.create_job(Job(id="job", source_id=source.id, status="done"))
            store.replace_clips("job", [self.CLIP])

            (found,) = client.get("/api/jobs/job/fillers").json()
            assert (found["word"], found["last_word"], found["text"]) == (1, 1, "um")
            assert client.get("/api/jobs/nope/fillers").status_code == 404

            change = {"cut_fillers": True}
            body = client.patch("/api/clips/c", json=change).json()
            assert body["duration_s"] == pytest.approx(4.4, abs=0.02)
            body = client.patch("/api/clips/c", json={"kept_fillers": [1, 1]}).json()
            assert (body["kept_fillers"], body["duration_s"]) == ([1], 5)
            assert client.patch("/api/clips/c", json={"kept_fillers": [6]}).status_code == 422

            assert body["clear_captions"] is True
            body = client.patch("/api/clips/c", json={"clear_captions": False}).json()
            assert body["clear_captions"] is False
