"""The natural voices: the sets, their process, which one is recommended, and reading ahead."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from trendknip import config, db, models, paths
from trendknip.api.create_voices import shipped_sample
from trendknip.create import readings, speech, understand
from trendknip.create.model import ComputerVoice, Creation, Options, Scene, Story, Video
from trendknip.create.voices import local, registry
from trendknip.create.voices.base import VoiceError
from trendknip.create.voices.recommend import recommended, tone_for
from trendknip.create.voices.spoken import spoken
from trendknip.db import creation_store
from trendknip.db.migrations import local_voices
from trendknip.pipeline import ffmpeg

#: A folder with the sets in it, as the app keeps them. Without it the real ones are skipped.
REAL = os.environ.get("TRENDKNIP_VOICE_SETS", "")


class TestTheList:
    @pytest.fixture(autouse=True)
    def without_the_voices_of_this_computer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Windows and macOS have some of their own."""
        monkeypatch.setattr(registry, "ENGINES", list(local.SETS))

    def test_every_voice(self) -> None:
        assert [len(registry.voices(language)) for language in ("en", "nl")] == [32, 16]  # type: ignore[arg-type]
        ids = [voice.id for voice in registry.voices()]
        assert len(set(ids)) == 48
        for language in ("en", "nl"):
            names = [v.name for v in registry.voices() if v.language == language]
            assert len(set(names)) == len(names)

    def test_every_voice_has_a_sample_in_the_app(self) -> None:
        files = [shipped_sample(voice) for voice in registry.voices()]
        assert all(file.is_file() for file in files)
        assert sum(file.stat().st_size for file in files) < 3_000_000

    def test_the_real_files_say_which_voices_there_are(self) -> None:
        names = {f.name for spec in models.VOICE_MODELS for f in spec.files}
        for voice in local.SUPERTONIC.voices():
            assert f"voice_styles/{voice.id.partition('/')[2]}.json" in names
        for voice in local.POKKA.voices():
            assert f"pokka-q8/voices/presets/{voice.id.partition('/')[2]}.safetensors" in names
        # Their licences ask for these.
        assert {"LICENSE", "pokka-q8/voices/ATTRIBUTION.md"} <= names


def tone_of(prompt: str) -> tuple[str, str]:
    plan = understand.understand(prompt)
    return plan.language, tone_for(plan, "any")


class TestRecommended:
    @pytest.mark.parametrize(
        ("prompt", "name"),
        [
            ('create an ad about my new company called "Social Media Kit"', "Danny"),
            ("a scary story about a house", "Vincent"),
            ("een eng verhaal over een huis", "Bram"),
            ('maak een advertentie voor mijn bedrijf "Loods 12"', "Sanne"),
            ("an exciting story about a race", "Max"),
            ("a story about a boat", "Danny"),
        ],
    )
    def test_it_fits_the_prompt(self, prompt: str, name: str) -> None:
        language, tone = tone_of(prompt)
        voice = recommended(language, tone)  # type: ignore[arg-type]
        assert (voice.name, voice.language) == (name, language)

    def test_different_stories_get_different_voices(self) -> None:
        names = [recommended("nl", "scary", n, varied=True).name for n in (1, 2, 3, 4)]
        assert names[:3] == ["Bram", "Sanne", "Joris"]
        assert names[3] == names[0]
        assert {recommended("nl", "scary", n).name for n in (1, 2, 3)} == {"Bram"}


@pytest.mark.parametrize(
    ("language", "text", "said"),
    [
        ("en", "Visit www.loods12.nl now", "double you, double you, double you,"),
        ("en", "Call 030-1234567.", "zero three zero"),
        ("en", "Open at 7 am", "seven"),
        ("en", "20% off", "twenty percent"),
        ("nl", "Kijk op www.loods12.nl", "punt loods twaalf punt"),
        ("nl", "Bel 030-1234567.", "nul drie nul"),
        ("nl", "20% korting", "twintig procent"),
    ],
)
def test_numbers_and_addresses(language: str, text: str, said: str) -> None:
    words = spoken(text, language)  # type: ignore[arg-type]
    assert len(words) == len(text.split()), "captions need one entry for each written word"
    assert said in " ".join(word for word in words if word).lower()


FAKE_READER = """
import json, sys, time, wave
for line in sys.stdin:
    ask = json.loads(line)
    what = ask["words"][0]
    if what == "hang": time.sleep(60)
    if what == "die": raise SystemExit(3)
    if what == "fail": print(json.dumps({"error": "ValueError"}), flush=True); continue
    with wave.open(ask["target"], "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000)
        f.writeframes(b"\\x00\\x30\\x00\\xd0" * 2000 * len(ask["words"]))
    times = [[n * 0.5, n * 0.5 + 0.4] for n in range(len(ask["words"]))]
    print(json.dumps({"times": times}), flush=True)
"""


@pytest.fixture
def reader(monkeypatch: pytest.MonkeyPatch) -> Iterator[local.LocalVoices]:
    """A set that is there, with a program in the place of the model."""
    monkeypatch.setattr(local, "_START", FAKE_READER)
    monkeypatch.setattr(models, "is_installed", lambda _: True)
    one = local.LocalVoices("kitten")
    yield one
    one.stop()


def no() -> bool:
    return False


class TestTheProcess:
    def test_it_stays_for_the_next_text(self, reader: local.LocalVoices, tmp_path: Path) -> None:
        voice = reader.voices()[0]
        times = reader.say("one two", voice, tmp_path / "a.wav", no)
        assert times == [(0.0, 0.4), (0.5, 0.9)]
        running = reader._process._running
        reader.say("three", voice, tmp_path / "b.wav", no)
        assert reader._process._running is running
        assert ffmpeg.probe(tmp_path / "b.wav").has_audio

    def test_stopping_ends_it_at_once(self, reader: local.LocalVoices, tmp_path: Path) -> None:
        voice, begun = reader.voices()[0], time.monotonic()
        with pytest.raises(ffmpeg.Cancelled):
            reader.say("hang", voice, tmp_path / "a.wav", lambda: time.monotonic() - begun > 0.3)
        assert time.monotonic() - begun < 5
        assert reader.say("again", voice, tmp_path / "a.wav", no)

    @pytest.mark.parametrize(("text", "message"), [("die", "stopped"), ("fail", "ValueError")])
    def test_a_fault_stays_in_there(
        self, reader: local.LocalVoices, tmp_path: Path, text: str, message: str
    ) -> None:
        voice = reader.voices()[0]
        with pytest.raises(VoiceError, match=message):
            reader.say(text, voice, tmp_path / "a.wav", no)
        assert reader.say("again", voice, tmp_path / "a.wav", no)

    def test_without_the_model(self, trendknip_home: Path, tmp_path: Path) -> None:
        with pytest.raises(VoiceError) as caught:
            local.KITTEN.say("x", local.KITTEN.voices()[0], tmp_path / "a.wav", no)
        assert caught.value.code == "voice_model_missing"


def test_the_times_of_the_voice_are_used_for_the_captions(
    reader: local.LocalVoices, tmp_path: Path
) -> None:
    scenes = [Scene(text="one two"), Scene(text="three four five")]
    sounds = speech.say_scenes(reader, reader.voices()[0], scenes, tmp_path)
    spoken_story = speech.join(sounds, 1.0, tmp_path)

    def listen(*_: object, **__: object) -> None:
        raise AssertionError("the speech recognition is not needed")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(speech, "_listen", listen)
        done = speech.with_words(spoken_story, scenes)
    assert [word.text for word in done.words] == ["one", "two", "three", "four", "five"]
    second = spoken_story.edges[1] / speech.RATE
    assert done.words[2].start == pytest.approx(second, abs=0.1)
    assert done.words[3].start == pytest.approx(second + 0.5, abs=0.1)
    assert all(a.end <= b.start + 0.001 for a, b in zip(done.words, done.words[1:], strict=False))


class TestReadingAhead:
    @pytest.fixture
    def made(
        self, trendknip_home: Path, reader: local.LocalVoices, monkeypatch: pytest.MonkeyPatch
    ) -> tuple[Creation, Video]:
        paths.ensure_layout()
        db.init()
        monkeypatch.setattr(readings, "SETS", (reader,))
        monkeypatch.setattr(readings.power, "on_battery", no)
        monkeypatch.setattr(readings, "set_of", lambda _: reader)
        plan = understand.understand("een verhaal over een boot")
        plan.language = "nl"
        creation = Creation(prompt="x", plan=plan, options=Options(), status="done")
        scenes = [Scene(text="een boot"), Scene(text="nog een boot")]
        story = Story(scenes=scenes)
        video = Video(creation_id=creation.id, position=1, status="done", story=story)
        creation.videos = [video]
        creation_store.add(creation)
        return creation, creation_store.get(creation.id).videos[0]  # type: ignore[union-attr]

    def test_every_voice_reads_the_story_the_one_in_use_first(
        self, made: tuple[Creation, Video]
    ) -> None:
        creation, video = made
        work = readings.Readings()
        assert work._one()
        assert work._one()
        voices = [voice.id for voice in registry.voices("nl") if voice.id.startswith("kitten")]
        ready = [voice for voice in voices if readings.is_ready(creation, video, voice)]
        assert ready == ["kitten:nl/sanne"]

        work.put_first(video.id, "kitten:nl/joris")
        assert work._one()
        assert work._one()
        assert readings.is_ready(creation, video, "kitten:nl/joris")
        while work._one():
            pass
        assert all(readings.is_ready(creation, video, voice) for voice in voices)

        # Of a changed sentence only that one is read again, for the voice in use first.
        assert video.story
        video.story.scenes[1].text = "twee boten"
        creation_store.update_video(video.id, story=video.story)
        assert work._one()
        assert readings.is_ready(creation, video, "kitten:nl/sanne")
        assert not readings.is_ready(creation, video, "kitten:nl/joris")

        # Starting the app again removes what the old sentence sounded like.
        before = len(list(readings.folder_of(creation, video).glob("voice-*.flac")))
        readings.remove_old()
        after = len(list(readings.folder_of(creation, video).glob("voice-*.flac")))
        assert (before, after) == (11, 7)

    def test_the_oldest_lose_it_first(
        self, made: tuple[Creation, Video], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        creation, video = made
        work = readings.Readings()
        while work._one():
            pass
        monkeypatch.setattr(readings, "LIMIT_BYTES", 1)
        assert not work._one()
        # The voice in use stays, so the video can still be made again.
        assert readings.is_ready(creation, video, "kitten:nl/sanne")
        assert not readings.is_ready(creation, video, "kitten:nl/daan")

    def test_it_waits_for_other_work_and_for_the_battery(
        self, made: tuple[Creation, Video], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        work = readings.Readings()
        assert not work._has_to_wait()
        monkeypatch.setattr(readings.power, "on_battery", lambda: True)
        assert work._has_to_wait()
        monkeypatch.setattr(readings.power, "on_battery", no)
        monkeypatch.setattr(readings.activity, "current", lambda: ["export"])
        assert work._has_to_wait()

    def test_a_broken_set_rests(
        self, made: tuple[Creation, Video], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(local, "_START", "raise SystemExit(4)")
        work = readings.Readings()
        assert work._one()
        assert not work._one()


@pytest.mark.models
@pytest.mark.skipif(not REAL, reason="TRENDKNIP_VOICE_SETS has the folder with the real sets.")
@pytest.mark.parametrize("one", local.SETS, ids=lambda one: one.id)
def test_the_real_sets(one: local.LocalVoices, trendknip_home: Path, tmp_path: Path) -> None:
    paths.models_dir().mkdir(parents=True, exist_ok=True)
    (paths.models_dir() / one.model_id).symlink_to(Path(REAL) / one.model_id)
    texts = {"en": "Call 030-1234567 before 7 am.", "nl": "Bel 030-1234567 vóór 7 uur."}
    try:
        for language, text in texts.items():
            voice = next(v for v in one.voices() if v.language == language)
            target = tmp_path / f"{language}.wav"
            times = one.say(text, voice, target, no)
            assert 2 < ffmpeg.probe(target).duration_s < 9
            assert (times is None) == (one.id == "supertonic")
            if times:
                assert len(times) == len(text.split())
                starts = [t[0] for t in times if t]
                assert starts == sorted(starts)
    finally:
        one.stop()


def test_settings_of_an_earlier_version(trendknip_home: Path) -> None:
    """The number of voices to choose from is gone: all of them are shown."""
    trendknip_home.mkdir(parents=True, exist_ok=True)
    create = {"voice_count": 25, "favourite_voices": ["system:x"], "speed": 1.1}
    paths.config_path().write_text(json.dumps({"create": create}))
    loaded = config.load().create
    assert (loaded.favourite_voices, loaded.speed, loaded.voices.en) == (["system:x"], 1.1, None)
    assert not list(paths.config_path().parent.glob("*.bad"))


def test_a_finished_video_of_an_earlier_version_keeps_its_voice(trendknip_home: Path) -> None:
    """Without a chosen voice it had the first one of the computer, not the recommended one."""
    paths.ensure_layout()
    db.init()
    creation = Creation(prompt="x", plan=understand.understand("a story about a boat"))
    creation_store.add(creation)
    with db.connection() as conn:
        conn.executescript(local_voices.SQL)
    voice = creation_store.get(creation.id).options.voice  # type: ignore[union-attr]
    assert isinstance(voice, ComputerVoice)
    assert voice.id == registry.FIRST_OF_SYSTEM
