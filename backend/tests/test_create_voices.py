"""The voices of the systems, and fitting a text to its sound."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from trendknip.create import speech
from trendknip.create.voices import registry, system
from trendknip.create.voices.base import Voice, VoiceError
from trendknip.pipeline import ffmpeg
from trendknip.pipeline.transcript import Word

MAC = """\
Albert              en_US    # Hello! My name is Albert.
Alice               it_IT    # Ciao! Mi chiamo Alice.
Ava (Premium)       en_US    # Hello! My name is Ava.
Daniel              en_GB    # Hello! My name is Daniel.
Eddy (Dutch (Netherlands)) nl_NL    # Hallo! Ik heet Eddy.
Ellen               nl_BE    # Hallo! Ik heet Ellen.
Samantha            en_US    # Hello! My name is Samantha.
Xander              nl_NL    # Hallo! Ik heet Xander.
Zoe (Enhanced)      en_US    # Hello! My name is Zoe.
"""


def test_the_voices_of_a_mac() -> None:
    assert [(voice.name, voice.language) for voice in system.parse_mac(MAC)] == [
        ("Ava (Premium)", "en"),
        ("Zoe (Enhanced)", "en"),
        ("Samantha", "en"),
        ("Xander", "nl"),
        ("Daniel", "en"),
        ("Ellen", "nl"),
    ]


def test_the_voices_of_windows() -> None:
    given = [
        {"id": r"HKEY\x\george", "name": "Microsoft George", "language": "en-GB", "gender": "Male"},
        {"id": r"HKEY\x\zira", "name": "Microsoft Zira", "language": "en-US", "gender": "Female"},
        {"id": r"HKEY\x\frank", "name": "Microsoft Frank", "language": "nl-NL", "gender": "Male"},
        {"id": r"HKEY\x\hedda", "name": "Microsoft Hedda", "language": "de-DE", "gender": "Female"},
    ]
    found = system.parse_windows(json.dumps(given))
    assert [(v.name, v.gender) for v in found] == [("Zira", "f"), ("Frank", "m"), ("George", "m")]
    assert found[0].id == r"system:HKEY\x\zira"
    # PowerShell writes a single one without the list around it.
    assert len(system.parse_windows(json.dumps(given[0]))) == 1
    assert system.parse_windows("oops") == system.parse_windows("") == []


def test_a_voice_that_hangs_can_be_stopped() -> None:
    started = time.monotonic()
    with pytest.raises(ffmpeg.Cancelled):
        system._run([sys.executable, "-c", "import time; time.sleep(60)"], "text", lambda: True)
    assert time.monotonic() - started < 10


def test_a_voice_that_fails() -> None:
    with pytest.raises(VoiceError, match="code 3"):
        system._run([sys.executable, "-c", "raise SystemExit(3)"], "text")
    with pytest.raises(VoiceError, match="cannot start"):
        system._run(["/no/such/program"], "text")


@pytest.mark.skipif(sys.platform == "linux", reason="Linux has no voice of its own.")
def test_the_real_voice_of_this_system(tmp_path: Path) -> None:
    found = registry.find("", "en")
    assert found, "This system has no English voice."
    engine, voice = found

    engine.say('He said: "Don\'t; stop!" & $left.', voice, tmp_path / "x.wav", lambda: False)

    info = ffmpeg.probe(tmp_path / "x.wav")
    assert info.has_audio
    assert info.duration_s > 1


def test_the_first_voice_when_the_chosen_one_is_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    class Two:
        id = "two"

        def voices(self) -> list[Voice]:
            return [Voice("two:a", "A", "en"), Voice("two:b", "B", "en"), Voice("two:c", "C", "nl")]

    monkeypatch.setattr(registry, "ENGINES", [Two()])
    chosen = [registry.find(name, "en") for name in ("two:b", "two:gone", "two:c", "")]
    assert [found[1].name for found in chosen if found] == ["B", "A", "A", "A"]


class TestPace:
    sounds = [np.zeros((round(s * speech.RATE), 2), np.float32) for s in (3.35, 4.35, 2.35)]

    def test_the_length_that_was_asked(self) -> None:
        natural = speech.natural_length(self.sounds)
        assert natural == pytest.approx(9 + 2 * speech.BREATH_S + speech.LAST_S)
        for seconds in (natural * 0.95, natural * 1.1):
            pace = speech.pace_for(self.sounds, seconds)
            assert speech.length_at(self.sounds, pace) == pytest.approx(seconds, rel=0.001)

    def test_never_faster_than_sounds_normal(self) -> None:
        assert speech.pace_for(self.sounds, 5) == speech.FASTEST
        assert speech.pace_for(self.sounds, 50) == speech.SLOWEST
        assert not speech.is_near(speech.length_at(self.sounds, speech.FASTEST), 5)
        assert speech.pace_for(self.sounds, speech.natural_length(self.sounds) + 0.1) == 1

    @pytest.mark.parametrize(("length", "near"), [(17, True), (23, True), (16.9, False)])
    def test_about_twenty_seconds(self, length: float, near: bool) -> None:
        assert speech.is_near(length, 20) is near


class TestTimes:
    def test_spread_over_the_sentence(self) -> None:
        words = speech.spread("One two. Extraordinary things!", 1, 5)
        assert [word.text for word in words] == ["One", "two.", "Extraordinary", "things!"]
        assert (words[0].start, words[-1].end) == (1, 5)
        assert words[2].duration > words[0].duration
        assert words[2].start - words[1].end > 0.2  # the rest after a sentence

    def test_known_words_get_the_time_that_was_heard(self) -> None:
        words = speech.spread("the big red dog runs home", 0, 6)
        heard = [Word("The", 0.1, 0.3), Word("bick", 0.4, 0.7), Word("red,", 0.8, 1.2)]
        heard += [Word("dog", 1.3, 1.6), Word("home.", 3.0, 3.4)]

        found = speech.timed(words, heard, [(0, 6)] * 6)

        assert [w.text for w in found] == ["the", "big", "red", "dog", "runs", "home"]
        big, red, runs, home = found[1], found[2], found[4], found[5]
        assert (red.start, red.end, home.start, home.end) == (0.8, 1.2, 3.0, 3.4)
        assert 0.3 <= big.start < big.end <= 0.8
        assert 1.6 <= runs.start < runs.end <= 3.0

    def test_a_word_never_leaves_its_scene(self) -> None:
        words = speech.spread("go now", 0, 1) + speech.spread("go home", 2, 3)
        heard = [Word("go", 2.1, 2.3), Word("home", 2.4, 2.8)]
        limits = [(0.0, 1.5), (0.0, 1.5), (1.5, 3.0), (1.5, 3.0)]

        found = speech.timed(words, heard, limits)

        assert found[1].end <= 1.5
        assert [w.start for w in found[2:]] == [2.1, 2.4]

    def test_nothing_was_heard(self) -> None:
        words = speech.spread("one two three", 0, 3)
        assert speech.timed(words, [], [(0, 3)] * 3) == words
