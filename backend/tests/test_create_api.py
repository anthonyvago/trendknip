"""From a prompt to clips, through the API. The AI, the pictures, and the voice are fakes."""

from __future__ import annotations

import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fake_create import FakePictures, FakeWriter, install, story
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import frame_at, loudness_of, run_ffmpeg
from robot_voice import Robot

from trendknip import app as app_module
from trendknip import config, paths
from trendknip.api.create_voices import SAMPLES
from trendknip.create import assemble
from trendknip.create.maker import maker
from trendknip.create.model import ComputerVoice, Picture
from trendknip.create.pictures.base import PictureError, SourceState, Wish
from trendknip.create.voices import fetching, registry
from trendknip.create.voices.base import Voice, VoiceError
from trendknip.create.voices.local import LocalVoices
from trendknip.db import creation_store, store
from trendknip.jobs.exports import render_clip
from trendknip.pipeline import encoders, ffmpeg
from trendknip.providers.base import ProviderError

pytestmark = pytest.mark.slow

ONE = (
    "I want a Roblox video, a viral one, come up with a story yourself, "
    "make the video approximately 20 seconds"
)


@pytest.fixture
def pictures() -> FakePictures:
    return FakePictures()


@pytest.fixture
def client(
    trendknip_home: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    monkeypatch.setattr(encoders, "hardware_encoder", lambda: None)
    fast = encoders.Encoder("libx264", ("-preset", "ultrafast", "-crf", "{q}"))
    monkeypatch.setattr(encoders, "SOFTWARE", fast)
    quick = [{"veryfast": "ultrafast"}.get(word, word) for word in assemble.ENCODE]
    monkeypatch.setattr(assemble, "ENCODE", quick)
    if "full_size" not in request.fixturenames:  # most tests look at other things
        monkeypatch.setattr(assemble, "WIDTH", 180)
        monkeypatch.setattr(assemble, "HEIGHT", 320)
    with make_client() as test_client:
        maker.start()
        yield test_client
        maker.stop()


@pytest.fixture
def fakes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, pictures: FakePictures
) -> tuple[FakeWriter, Robot]:
    return install(monkeypatch, pictures)


@pytest.fixture
def full_size() -> None:
    """The size that users get."""


@pytest.fixture
def writer(fakes: tuple[FakeWriter, Robot]) -> FakeWriter:
    return fakes[0]


@pytest.fixture
def robot(fakes: tuple[FakeWriter, Robot]) -> Robot:
    return fakes[1]


def create(client: TestClient, prompt: str = ONE, **more: Any) -> dict[str, Any]:
    response = client.post("/api/create", json={"prompt": prompt, **more})
    assert response.status_code == 201, response.text
    return response.json()


def wait(
    client: TestClient, creation: dict[str, Any], until: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    for _ in range(1200):
        now = client.get(f"/api/create/{creation['id']}").json()
        if until(now):
            return now
        time.sleep(0.1)
    raise AssertionError([(v["status"], v["step"], v["error_code"]) for v in now["videos"]])


def finished(client: TestClient, creation: dict[str, Any]) -> dict[str, Any]:
    return wait(client, creation, lambda c: c["status"] != "working")


def post(client: TestClient, creation: dict[str, Any], route: str, /, **data: Any) -> Any:
    return client.post(f"/api/create/{creation['id']}/{route}", json=data)


def error_of(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


class TestOneVideo:
    def test_from_prompt_to_file(
        self, full_size: None, client: TestClient, writer: FakeWriter
    ) -> None:
        """The second example of the owner."""
        started = create(client)
        assert len(started["videos"]) == 1

        done = finished(client, started)

        (video,) = done["videos"]
        assert (done["status"], video["status"], video["error_code"]) == ("done", "done", None)
        assert len(writer.questions) == 1
        (clip,) = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        assert (clip["id"], clip["status"], clip["provider"]) == (video["clip_id"], "kept", "made")
        assert (clip["title"], clip["hashtags"]) == (
            "The lantern that came back",
            ["mystery"],
        )
        assert 17 <= clip["duration_s"] <= 23

        result = Path(render_clip(clip["id"]).path)

        info = ffmpeg.probe(result)
        assert (info.width, info.height) == (1080, 1920)
        assert 17 <= info.duration_s <= 23
        assert loudness_of(result) == pytest.approx(-14, abs=1)
        # Every scene has its own picture, at its own time.
        scenes = video["story"]["scenes"]
        top = [
            frame_at(result, (s["start_s"] + s["end_s"]) / 2)[100:300].mean(axis=(0, 1))
            for s in scenes
        ]
        assert all(abs(a - b).max() > 5 for a, b in zip(top, top[1:], strict=False))
        assert scenes[-1]["end_s"] == pytest.approx(clip["duration_s"], abs=0.01)

        words = client.get(f"/api/clips/{clip['id']}/words").json()
        assert " ".join(w["text"] for w in words) == " ".join(s["text"] for s in scenes)

    def test_the_project(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        job = client.get(f"/api/jobs/{done['job_id']}").json()
        assert (job["status"], job["source"]["type"]) == ("done", "made")
        assert job["source"]["rights"]["basis"] == "made"
        assert job["source"]["title"] == "Roblox"
        preview = done["videos"][0]["preview"]
        assert client.get(preview["url"]).status_code == 200
        assert preview["end_s"] > 17
        thumbnail = done["videos"][0]["story"]["scenes"][0]["picture"]["thumbnail_url"]
        assert client.get(thumbnail).content[:2] == b"\xff\xd8"
        # Nobody can claim it as their own.
        source = job["source"]["id"]
        response = client.put(f"/api/sources/{source}/rights", json={"basis": "made"})
        assert response.status_code == 422

    def test_a_story_that_is_too_short_for_the_voice_is_written_again(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        plan = {"seconds": 30}
        writer.answer = lambda number: {
            **story(0),
            "scenes": story(0)["scenes"] + (story(1)["scenes"][1:5] if number else []),
        }
        done = finished(client, create(client, plan=plan))
        assert len(writer.questions) == 2
        assert client.get(f"/api/jobs/{done['job_id']}/clips").json()[0]["duration_s"] >= 25.5

    def test_a_given_story_is_said_word_for_word(
        self, client: TestClient, writer: FakeWriter, robot: Robot
    ) -> None:
        text = "This is my own story. " + " ".join(s["text"] for s in story(3)["scenes"])

        done = finished(client, create(client, f"make a video with this text: {text}"))

        assert writer.questions == []
        assert " ".join(robot.said) == text
        assert done["videos"][0]["status"] == "done"


class TestSeveral:
    def test_five_different_videos_in_one_project(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        """The first example of the owner, shorter."""
        prompt = (
            "generate me 5 short videos to post on YouTube Shorts based on Roblox stories. "
            "All 5 must be different stories."
        )
        # The third answer looks like the first one, so it is asked again.
        writer.answer = lambda number: story({2: 0}.get(number, number))

        done = finished(client, create(client, prompt, plan={"seconds": 20}))

        assert [video["status"] for video in done["videos"]] == ["done"] * 5
        assert len(writer.questions) == 6
        assert len({video["story"]["title"] for video in done["videos"]}) == 5
        clips = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        assert len(clips) == 5
        for clip in clips:
            words = client.get(f"/api/clips/{clip['id']}/words?context_s=60").json()
            assert words[0]["index"] == clip["start_word"]
            assert words[-1]["index"] == clip["end_word"]
        edges = sorted((clip["start_s"], clip["end_s"]) for clip in clips)
        assert all(a[1] == pytest.approx(b[0]) for a, b in zip(edges, edges[1:], strict=False))
        response = client.patch(f"/api/clips/{clips[0]['id']}", json={"end_word": 200})
        assert response.json()["detail"]["code"] == "bad_range"

    def test_one_that_fails_does_not_stop_the_others(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        def answer(number: int) -> dict[str, Any]:
            if number == 0:
                raise ProviderError("ai_bad_answer", "nonsense")
            return story(number)

        writer.answer = answer
        done = finished(client, create(client, "3 videos about hills of 20 seconds"))

        first, *others = done["videos"]
        assert (first["status"], first["error_code"]) == ("failed", "ai_bad_answer")
        assert [video["status"] for video in others] == ["done", "done"]

        post(client, done, f"videos/{first['id']}/make")
        again = finished(client, done)
        assert again["videos"][0]["status"] == "done"
        assert again["job_id"] == done["job_id"]


class TestChanging:
    def test_a_new_text_makes_only_what_depends_on_it(
        self, client: TestClient, writer: FakeWriter, robot: Robot, pictures: FakePictures
    ) -> None:
        done = finished(client, create(client, "2 videos about hills of 20 seconds"))
        first, second = done["videos"]
        clips = {c["id"]: c for c in client.get(f"/api/jobs/{done['job_id']}/clips").json()}
        # What the user did with the other clip has to survive.
        word = str(clips[second["clip_id"]]["start_word"])
        edit = {"word_edits": {word: "HELLO"}, "caption_style": "karaoke_fill"}
        client.patch(f"/api/clips/{second['clip_id']}", json=edit)
        client.patch(f"/api/clips/{first['clip_id']}", json={"caption_style": "boxed"})
        robot.said.clear()
        pictures.wishes.clear()

        scenes = [
            {key: scene[key] for key in ("id", "text", "wish")}
            for scene in first["story"]["scenes"]
        ]
        scenes[1]["text"] = "Everybody near the harbour laughed."
        url = f"/api/create/{done['id']}/videos/{first['id']}"
        changed = client.patch(url, json={"scenes": scenes, "title": "Another title"}).json()
        assert changed["videos"][0]["outdated"]
        assert changed["videos"][0]["story"]["scenes"][1]["shows"] is None
        assert post(client, done, f"videos/{first['id']}/make").status_code == 200

        again = finished(client, done)

        assert robot.said == ["Everybody near the harbour laughed."]
        assert len(pictures.wishes) == 1
        assert not again["videos"][0]["outdated"]
        after = {c["id"]: c for c in client.get(f"/api/jobs/{done['job_id']}/clips").json()}
        mine, other = after[first["clip_id"]], after[second["clip_id"]]
        assert (mine["title"], mine["caption_style"]) == ("Another title", "boxed")
        assert mine["start_s"] > clips[second["clip_id"]]["start_s"]
        assert other["word_edits"] == {word: "HELLO"}
        assert (other["start_s"], other["end_s"]) == (
            clips[second["clip_id"]]["start_s"],
            clips[second["clip_id"]]["end_s"],
        )
        files = list(paths.media_dir().glob("*/source*.mp4"))
        assert len(files) == 1

    def test_another_story_with_a_wish(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        video = done["videos"][0]
        response = post(client, done, f"videos/{video['id']}/rewrite", wish="with a dog")
        assert response.status_code == 200

        again = finished(client, done)

        assert "with a dog" in writer.questions[-1]
        assert again["videos"][0]["story"]["title"] != video["story"]["title"]
        assert again["videos"][0]["clip_id"] == video["clip_id"]

    def test_another_picture_for_one_scene(
        self, client: TestClient, writer: FakeWriter, pictures: FakePictures
    ) -> None:
        done = finished(client, create(client))
        video = done["videos"][0]
        scene = video["story"]["scenes"][2]
        path = f"videos/{video['id']}/scenes/{scene['id']}/picture"

        found = post(client, done, path, source="drawn").json()["videos"][0]

        picture = found["story"]["scenes"][2]["picture"]
        assert picture["chosen"]
        assert picture["ref"] != scene["picture"]["ref"]
        assert found["outdated"]
        assert error_of(post(client, done, path, source="nope")) == (409, "picture_source_missing")

    def test_one_more_video(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        assert post(client, done, "videos").status_code == 200
        again = finished(client, done)
        assert [video["position"] for video in again["videos"]] == [1, 2]
        assert again["videos"][1]["status"] == "done"


class TestOwnVoice:
    def test_the_user_reads_it(
        self, client: TestClient, writer: FakeWriter, robot: Robot, tmp_path: Path
    ) -> None:
        options = {"voice": {"kind": "own"}}
        waiting = finished(client, create(client, options=options))
        video = waiting["videos"][0]
        assert (video["status"], robot.said) == ("needs_voice", [])
        text = " ".join(scene["text"] for scene in video["story"]["scenes"])
        robot.say(text, robot.voices()[0], tmp_path / "me.wav", lambda: False)

        path = f"videos/{video['id']}/voice"
        assert error_of(post(client, waiting, path, path="/nope.wav")) == (404, "file_missing")
        with (tmp_path / "me.wav").open("rb") as sound:
            url = f"/api/create/{waiting['id']}/{path}/upload"
            assert client.post(url, files={"file": ("me.wav", sound)}).status_code == 200

        done = finished(client, waiting)
        assert done["videos"][0]["status"] == "done"
        times = [(s["start_s"], s["end_s"]) for s in done["videos"][0]["story"]["scenes"]]
        assert all(a[1] == b[0] and a[1] > a[0] for a, b in zip(times, times[1:], strict=False))


class OtherVoice:
    """Another source of voices, which counts what it reads out."""

    id = "natural"

    def __init__(self, robot: Robot) -> None:
        self.robot = robot
        self.characters = 0
        self.fails = False
        #: How fast it speaks, next to the other one.
        self.tempo = 1.0

    def voices(self) -> list[Voice]:
        return [Voice("natural:Kore", "Kore", "en", "f")]

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        self.characters += len(text)
        if self.fails:
            raise VoiceError("no", "voice_failed")
        plain = target.with_name("plain.wav")
        self.robot.say(text, voice, plain, cancelled)
        run_ffmpeg("-i", str(plain), "-af", f"atempo={self.tempo}", str(target))


class TestAnotherVoice:
    @pytest.fixture
    def other(self, robot: Robot, monkeypatch: pytest.MonkeyPatch) -> OtherVoice:
        other = OtherVoice(robot)
        monkeypatch.setattr(registry, "ENGINES", [*registry.ENGINES, other])
        return other

    def test_everything_but_the_voice_stays(
        self,
        client: TestClient,
        writer: FakeWriter,
        other: OtherVoice,
        pictures: FakePictures,
    ) -> None:
        done = finished(client, create(client, options={"voice": {"kind": "computer"}}))
        video = done["videos"][0]
        assert (video["voice"]["source"], video["can_undo_voice"]) == ("robot", False)
        url = f"/api/clips/{video['clip_id']}"
        clip = client.get(f"/api/jobs/{done['job_id']}/clips").json()[0]
        edit = {"word_edits": {str(clip["start_word"] + 1): "HEARD"}, "title": "My title"}
        client.patch(url, json={**edit, "caption_style": "boxed"})
        drawn = len(pictures.wishes)
        speak = f"videos/{video['id']}/speak"

        assert post(client, done, speak, voice={"id": "natural:Kore"}).status_code == 200

        spoken = finished(client, done)["videos"][0]
        length = sum(len(s["text"]) for s in video["story"]["scenes"])
        assert other.characters == length
        assert spoken["voice"]["id"] == "natural:Kore"
        assert spoken["story"]["title"] == video["story"]["title"]
        assert len(pictures.wishes) == drawn
        (after,) = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        assert (after["title"], after["caption_style"]) == ("My title", "boxed")
        assert after["word_edits"] == {str(after["start_word"] + 1): "HEARD"}
        assert after["start_word"] > clip["start_word"]

        # Back and forth asks nothing: everything that was said is still there.
        for voice in ("robot", "natural"):
            assert post(client, done, f"{speak}/undo").status_code == 200
            back = finished(client, done)["videos"][0]
            assert back["voice"]["source"] == voice
        assert other.characters == length

    @pytest.mark.parametrize("tempo", [0.6, 1.5])
    def test_it_never_touches_the_story(
        self,
        client: TestClient,
        writer: FakeWriter,
        other: OtherVoice,
        pictures: FakePictures,
        monkeypatch: pytest.MonkeyPatch,
        tempo: float,
    ) -> None:
        """Nothing is written, checked, looked for, or drawn: also when the voice is so slow
        or fast that a new story would have another length."""
        done = finished(client, create(client))
        video = done["videos"][0]
        before = creation_store.get(done["id"]).videos[0].story
        asked, found = len(writer.questions), pictures._found

        def never(*_: object, **__: object) -> None:
            raise AssertionError("not for another voice")

        for name in ("stories.write", "build_provider", "sources", "allowed_sources"):
            monkeypatch.setattr(f"trendknip.create.maker.{name}", never)
        pictures.fails = PictureError("picture_failed", "no")
        other.tempo = tempo
        post(client, done, f"videos/{video['id']}/speak", voice={"id": "natural:Kore"})
        spoken = finished(client, done)["videos"][0]

        assert (spoken["status"], spoken["error_code"]) == ("done", None)
        after = creation_store.get(done["id"]).videos[0].story
        same = [(s.id, s.text, s.wish, s.shows, s.title, s.picture) for s in before.scenes]
        assert [(s.id, s.text, s.wish, s.shows, s.title, s.picture) for s in after.scenes] == same
        times = {"scenes"}
        assert after.model_dump(exclude=times) == before.model_dump(exclude=times)
        assert (len(writer.questions), pictures._found) == (asked, found)

        # Picture and sound stay together, and every scene has its picture on time.
        (clip,) = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        made = clip["end_s"] - clip["start_s"]
        was = before.scenes[-1].end_s
        assert (made > was) if tempo < 1 else (made < was)
        source = store.get_source(store.get_job(done["job_id"]).source_id)
        streams = ffmpeg.probe(Path(source.path))
        assert streams.duration_s == pytest.approx(clip["end_s"], abs=0.15)
        middle = [clip["start_s"] + (s.start_s + s.end_s) / 2 for s in after.scenes]
        colours = [shown(Path(source.path), at) for at in middle]
        assert len({tuple(c // 8 for c in colour) for colour in colours}) == len(after.scenes)
        earlier = [shown(Path(source.path), (s.start_s + s.end_s) / 2) for s in before.scenes]
        for now, then in zip(colours, earlier, strict=True):
            assert now == pytest.approx(then, abs=12)

    def test_a_voice_that_fails(
        self, client: TestClient, writer: FakeWriter, other: OtherVoice
    ) -> None:
        done = finished(client, create(client, options={"voice": {"kind": "computer"}}))
        speak = f"videos/{done['videos'][0]['id']}/speak"
        other.fails = True
        post(client, done, speak, voice={"id": "natural:Kore"})
        assert finished(client, done)["videos"][0]["error_code"] == "voice_failed"
        # The voice from before still works.
        post(client, done, f"{speak}/undo")
        back = finished(client, done)["videos"][0]
        assert (back["status"], back["voice"]["source"]) == ("done", "robot")

    def test_listening_before_choosing(
        self, client: TestClient, writer: FakeWriter, other: OtherVoice
    ) -> None:
        done = finished(client, create(client))
        video = done["videos"][0]
        place = f"videos/{video['id']}"
        readings_of = f"/api/create/{done['id']}/{place}/readings"
        assert client.get(readings_of).json() == {"ready": ["robot:en"]}

        whole = post(client, done, f"{place}/sample", voice_id="robot:en")
        begin = post(client, done, f"{place}/sample", voice_id="natural:Kore")
        assert (whole.status_code, begin.status_code) == (200, 200)
        assert len(whole.content) > 3 * len(begin.content)
        assert other.characters == len(video["story"]["scenes"][0]["text"])

        # What was heard is used again, and what was chosen becomes a favourite.
        post(client, done, f"{place}/speak", voice={"id": "natural:Kore"})
        finished(client, done)
        assert other.characters == sum(len(s["text"]) for s in video["story"]["scenes"])
        favourites = client.get("/api/settings").json()["create"]["favourite_voices"]
        assert favourites == ["natural:Kore"]

    def test_a_sample_of_every_voice(self, client: TestClient, other: OtherVoice) -> None:
        listed = client.get("/api/create/voices?language=en").json()
        voice = next(voice for voice in listed if voice["source"] == "natural")
        for _ in range(2):
            assert client.get(voice["sample_url"]).status_code == 200
        assert other.characters == len(SAMPLES["en"])


def shown(file: Path, at_s: float) -> list[int]:
    """The colour in the middle of the picture."""
    small = ["-vf", "crop=8:8,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    command = [ffmpeg.ffmpeg_path(), "-v", "error", "-ss", str(at_s), "-i", str(file)]
    done = subprocess.run([*command, "-frames:v", "1", *small], capture_output=True, check=True)
    return list(done.stdout)


class TestDownloading:
    """The recommended voice is in a set that is not there."""

    @pytest.fixture
    def sets(self, robot: Robot, monkeypatch: pytest.MonkeyPatch) -> tuple[LocalVoices, list[str]]:
        one = LocalVoices("kitten")
        downloads: list[str] = []
        installed = [False]
        voice = one.voices()[0]
        monkeypatch.setattr(one, "say", robot.say)
        monkeypatch.setattr(one, "is_installed", lambda: installed[0])
        monkeypatch.setattr(registry, "ENGINES", [one])
        for place in ("trendknip.api.create", "trendknip.create.project"):
            monkeypatch.setattr(f"{place}.set_of", lambda _: one)
        for place in ("trendknip.create.maker", "trendknip.api.create"):
            monkeypatch.setattr(f"{place}.recommended", lambda *_, **__: voice)

        def wait_for(wanted: LocalVoices, on_progress: Callable[[float], None], _: object) -> None:
            on_progress(0.5)
            downloads.append(wanted.model_id)
            installed[0] = True

        monkeypatch.setattr(fetching.fetcher, "wait_for", wait_for)
        return one, downloads

    def test_it_waits_for_the_voice_without_a_question(
        self, client: TestClient, writer: FakeWriter, sets: tuple[LocalVoices, list[str]]
    ) -> None:
        done = finished(client, create(client))
        assert (done["videos"][0]["status"], sets[1]) == ("done", ["voices-kitten"])

    def test_with_the_switch_off_only_after_a_yes(
        self, client: TestClient, writer: FakeWriter, sets: tuple[LocalVoices, list[str]]
    ) -> None:
        client.put("/api/settings", json={"create": {"auto_voices": False}})
        refused = client.post("/api/create", json={"prompt": ONE})
        assert error_of(refused) == (409, "voice_download_required")
        assert refused.json()["detail"]["sets"] == ["kitten"]
        assert client.get("/api/create").json() == []

        done = finished(client, create(client, confirm_download=True))
        assert (done["videos"][0]["status"], sets[1]) == ("done", ["voices-kitten"])
        assert client.get("/api/settings").json()["create"]["voice_sets"] == ["kitten"]

    def test_a_deleted_set_asks_again(
        self,
        client: TestClient,
        writer: FakeWriter,
        sets: tuple[LocalVoices, list[str]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        done = finished(client, create(client))
        video = done["videos"][0]
        assert client.delete("/api/models/voices-kitten").status_code == 204
        assert client.get("/api/settings").json()["create"]["deleted_voice_sets"] == ["kitten"]
        monkeypatch.setattr(sets[0], "is_installed", lambda: False)

        # What was said is still there, so the same story needs no voice.
        assert post(client, done, f"videos/{video['id']}/make").status_code == 200
        finished(client, done)
        refused = post(client, done, f"videos/{video['id']}/rewrite")
        assert error_of(refused) == (409, "voice_download_required")
        client.post("/api/create/voice-sets", json={"ids": ["kitten"]})
        assert client.get("/api/settings").json()["create"]["deleted_voice_sets"] == []
        assert post(client, done, f"videos/{video['id']}/rewrite").status_code == 200

    def test_the_rules_come_before_the_first_use(
        self,
        client: TestClient,
        writer: FakeWriter,
        sets: tuple[LocalVoices, list[str]],
    ) -> None:
        """Also when the files are there, and also for listening to the own story."""
        one, _ = sets
        done = finished(client, create(client))
        one.needs_terms = True
        place = f"videos/{done['videos'][0]['id']}"
        other = {"id": one.voices()[1].id}
        heard = post(client, done, f"{place}/sample", voice_id=other["id"])
        refused = post(client, done, f"{place}/speak", voice=other)
        for response in (heard, refused):
            assert error_of(response) == (409, "voice_terms_required")
        assert refused.json()["detail"]["sets"] == ["kitten"]
        assert post(client, done, f"{place}/speak", voice=other, accept_terms=True).is_success
        spoken = finished(client, done)["videos"][0]
        assert (spoken["status"], spoken["voice"]["id"]) == ("done", other["id"])
        # Once is enough.
        third = {"id": one.voices()[2].id}
        assert post(client, done, f"{place}/speak", voice=third).is_success
        finished(client, done)

    def test_a_set_that_does_not_exist(self, client: TestClient) -> None:
        for route in ("", "/first", "/terms"):
            response = client.post(f"/api/create/voice-sets{route}", json={"ids": ["x"]})
            assert response.status_code == 404


class TestMadeWithAnOlderVersion:
    """Finished videos with a voice or pictures of a service that the app no longer uses."""

    @pytest.fixture(params=["elevenlabs:abcdefgh12345678", "gemini:Kore"])
    def old(
        self, client: TestClient, writer: FakeWriter, request: pytest.FixtureRequest
    ) -> dict[str, Any]:
        done = finished(client, create(client))
        video = creation_store.get(done["id"]).videos[0]
        for scene in video.story.scenes[:3]:
            scene.picture.source = "ai_video" if scene.picture.ref == "1" else "ai_image"
            scene.picture.synthetic = True
        voice = ComputerVoice(id=request.param, name="Noa")
        creation_store.update_video(video.id, story=video.story)
        creation_store.set_voices(video.id, voice, video.voice_before)
        return client.get(f"/api/create/{done['id']}").json()

    def test_it_opens_and_exports(self, client: TestClient, old: dict[str, Any]) -> None:
        video = old["videos"][0]
        assert (video["status"], video["voice"]["name"]) == ("done", "Noa")
        assert video["disclose"]
        for scene in video["story"]["scenes"]:
            assert client.get(scene["picture"]["thumbnail_url"]).status_code == 200
        assert client.get(video["preview"]["url"]).status_code == 200
        assert Path(render_clip(video["clip_id"]).path).stat().st_size > 1000

    def test_it_can_get_another_voice(
        self, client: TestClient, old: dict[str, Any], pictures: FakePictures
    ) -> None:
        drawn = len(pictures.wishes)
        here = client.get("/api/create/voices?language=en").json()[0]["id"]
        speak = f"videos/{old['videos'][0]['id']}/speak"
        assert post(client, old, speak, voice={"id": here}).status_code == 200
        (video,) = finished(client, old)["videos"]
        assert (video["status"], video["voice"]["id"]) == ("done", here)
        assert len(pictures.wishes) == drawn

    def test_another_story_gets_a_voice_that_is_there(
        self, client: TestClient, old: dict[str, Any]
    ) -> None:
        post(client, old, f"videos/{old['videos'][0]['id']}/rewrite")
        (video,) = finished(client, old)["videos"]
        assert (video["status"], video["voice"]["source"]) == ("done", "robot")


class TestStopping:
    def test_cancel_and_go_on(self, client: TestClient, writer: FakeWriter) -> None:
        go = threading.Event()
        writer.before = lambda: go.wait(20) and None
        creation = create(client, "3 videos about hills of 20 seconds")
        wait(client, creation, lambda c: c["videos"][0]["step"] == "story")
        assert client.get("/api/health").json()["work"] == ["create"]

        stopped = post(client, creation, "cancel").json()
        go.set()

        assert stopped["status"] == "cancelled"
        assert {video["status"] for video in stopped["videos"]} == {"cancelled"}
        for _ in range(100):
            if not maker.is_working():
                break
            time.sleep(0.1)
        assert client.get("/api/health").json()["work"] == []

        post(client, creation, "resume")
        assert [v["status"] for v in finished(client, creation)["videos"]] == ["done"] * 3

    def test_one_video(self, client: TestClient, writer: FakeWriter) -> None:
        creation = create(client, "2 videos about hills of 20 seconds")
        post(client, creation, f"videos/{creation['videos'][1]['id']}/cancel")
        done = finished(client, creation)
        assert [video["status"] for video in done["videos"]] == ["done", "cancelled"]

    def test_after_a_restart_it_goes_on(self, client: TestClient, writer: FakeWriter) -> None:
        hold = threading.Event()
        writer.before = lambda: hold.wait(20) and None
        creation = create(client)
        wait(client, creation, lambda c: c["videos"][0]["step"] == "story")
        stopping = threading.Thread(target=maker.stop)
        stopping.start()
        hold.set()
        stopping.join()
        assert client.get(f"/api/create/{creation['id']}").json()["status"] == "working"

        maker.start()

        assert finished(client, creation)["videos"][0]["status"] == "done"

    def test_deleting_leaves_the_project(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        assert client.delete(f"/api/create/{done['id']}").status_code == 204
        assert client.get("/api/create").json() == []
        assert list(paths.creations_dir().iterdir()) == []
        assert len(client.get(f"/api/jobs/{done['job_id']}/clips").json()) == 1

    def test_a_deleted_project_is_made_anew(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        job = store.get_job(done["job_id"])
        assert job
        assert client.delete(f"/api/sources/{job.source_id}").status_code == 204
        video = client.get(f"/api/create/{done['id']}").json()["videos"][0]
        assert (video["clip_id"], video["preview"]) == (None, None)

        post(client, done, f"videos/{video['id']}/make")

        again = finished(client, done)
        assert again["job_id"] != done["job_id"]
        assert again["videos"][0]["preview"]["start_s"] == 0


class TestRefusing:
    def test_no_prompt_or_not_for_us(self, client: TestClient, writer: FakeWriter) -> None:
        for prompt, code in (("  ", "prompt_empty"), ("a porn video", "prompt_unsuitable")):
            assert error_of(client.post("/api/create", json={"prompt": prompt})) == (422, code)

    def test_without_an_ai(self, client: TestClient, writer: FakeWriter) -> None:
        client.put("/api/settings", json={"active_provider": "quick"})
        response = client.post("/api/create", json={"prompt": "a story about a submarine"})
        assert error_of(response) == (409, "writer_missing")
        assert client.get("/api/create/choices").json()["writer"]["ready"] is False
        own = [" ".join(s["text"] for s in story(n)["scenes"]) for n in (1, 2)]
        done = finished(client, create(client, "", stories=own))
        assert [video["status"] for video in done["videos"]] == ["done", "done"]

    def test_the_app_tells_a_story_without_any_ai(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        client.put("/api/settings", json={"active_provider": "quick"})
        told = client.post("/api/create/understand", json={"prompt": ONE}).json()
        assert told["stories"] >= 10
        assert 40 <= told["longest_s"] <= 60
        other = client.post("/api/create/understand", json={"prompt": "a submarine"}).json()
        assert (other["stories"], other["longest_s"]) == (0, None)

        done = finished(client, create(client))

        assert writer.questions == []
        video = done["videos"][0]
        assert video["status"] == "done"
        (clip,) = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        assert 17 <= clip["duration_s"] <= 23
        assert clip["title"] == video["story"]["title"]

        post(client, done, "cancel")
        response = post(client, done, f"videos/{video['id']}/rewrite", wish="with a dog")
        assert error_of(response) == (409, "writer_missing")

    def test_an_own_story_decides_the_language(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        dutch = "Lina zag een deur die er gisteren nog niet was. Ze klopte en er klopte iets terug."
        told = create(client, "a video about a door", stories=[dutch])
        assert told["plan"]["language"] == "nl"
        chosen = create(client, "a video in English about a door", stories=[dutch])
        assert chosen["plan"]["language"] == "en"

    def test_a_server_elsewhere_needs_a_notice(
        self, client: TestClient, writer: FakeWriter
    ) -> None:
        providers = {"ollama": {"base_url": "http://192.168.1.9:11434", "model": "m"}}
        client.put("/api/settings", json={"providers": providers})
        response = client.post("/api/create", json={"prompt": "a story about a submarine"})
        assert error_of(response) == (409, "ai_notice_required")
        assert response.json()["detail"]["server"] == "http://192.168.1.9:11434"

    def test_a_voice_that_is_not_there(self, client: TestClient, writer: FakeWriter) -> None:
        options = {"voice": {"kind": "computer", "id": "system:gone"}}
        response = client.post("/api/create", json={"prompt": ONE, "options": options})
        assert error_of(response) == (404, "voice_missing")

    def test_bad_changes(self, client: TestClient, writer: FakeWriter) -> None:
        done = finished(client, create(client))
        url = f"/api/create/{done['id']}/videos/{done['videos'][0]['id']}"
        for scenes, code in (
            ([{"text": "(sigh)"}], "story_unusable"),
            ([{"text": "He was naked."}], "prompt_unsuitable"),
            ([], "invalid_request"),
        ):
            assert error_of(client.patch(url, json={"scenes": scenes})) == (422, code)
        assert client.get("/api/create/nope").status_code == 404


def test_pieces_of_other_shapes_fill_the_frame(tmp_path: Path) -> None:
    """A wide video that is too short, and a still picture that moves."""
    from media_files import make_video, run_ffmpeg

    from trendknip.create.model import Picture

    wide = make_video(tmp_path / "it's.mp4", size="640x360", duration_s=1)
    still = tmp_path / "still.png"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc2=s=600x400:d=1", "-frames:v", "1", str(still))
    pieces = [
        assemble.make_piece(
            Picture(source="x", ref="x", kind=kind, file=str(file)), 45, tmp_path, number=number
        )
        for number, (kind, file) in enumerate((("video", wide), ("image", still)))
    ]

    whole = assemble.join(pieces, tmp_path / "whole.mp4")

    info = ffmpeg.probe(whole)
    assert (info.width, info.height, info.fps) == (1080, 1920, 30)
    assert info.duration_s == pytest.approx(3, abs=0.02)
    assert abs(frame_at(whole, 1.6) - frame_at(whole, 2.9)).mean() > 2


class Shelf(FakePictures):
    """A website that only has something for the words it knows."""

    def __init__(self, *known: str, name: str = "pexels", **more: Any) -> None:
        super().__init__(name, **more)
        self.known = known
        self.searched: list[str] = []
        self.ready = True

    def state(self) -> SourceState:
        return replace(self._state, ready=self.ready)

    def find(self, wish: Wish, used: Sequence[Picture]) -> Picture | None:
        self.searched.append(wish.text)
        if self.known and not any(word in wish.text for word in self.known):
            return None
        return super().find(wish, used)


AD = 'An ad for my company "Social Media Kit", which teaches people to edit their photos'


class TestRealPictures:
    """A video with real pictures never turns into a drawn one by itself."""

    def use(self, patch: pytest.MonkeyPatch, *sources: FakePictures) -> FakePictures:
        drawn = FakePictures("drawn")
        install(patch, drawn, *sources)
        # The app writes the ad itself.
        config.update(lambda settings: settings.model_copy(update={"active_provider": "quick"}))
        return drawn

    def test_it_stops_before_anything_is_made(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shelf = Shelf()
        shelf.ready = False
        drawn = self.use(monkeypatch, shelf)

        refused = client.post("/api/create", json={"prompt": AD})
        assert error_of(refused) == (409, "pictures_missing")
        assert client.get("/api/create").json() == []
        assert client.post("/api/create/understand", json={"prompt": AD}).json()["style"] == (
            "realistic"
        )

        anyway = create(client, AD, plan={"style": "drawn"})
        done = finished(client, anyway)
        assert {s["picture"]["source"] for s in done["videos"][0]["story"]["scenes"]} == {"drawn"}
        assert drawn.requests

    def test_stock_is_used_although_the_settings_say_drawn(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shelf = Shelf("phone")
        drawn = self.use(monkeypatch, shelf)

        done = finished(client, create(client, AD))

        (video,) = done["videos"]
        assert video["status"] == "done", video["error_code"]
        pictures = [scene["picture"] for scene in video["story"]["scenes"]]
        # A scene without an answer took something else from a search that had one.
        assert {picture["source"] for picture in pictures} == {"pexels"}
        assert len({picture["ref"] for picture in pictures}) == len(pictures)
        assert drawn.requests == 0
        assert not video["disclose"]

    def test_words_on_a_card_when_there_is_nothing(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shelf = Shelf()
        drawn = self.use(monkeypatch, shelf)
        give = shelf.find
        monkeypatch.setattr(shelf, "find", lambda w, u: give(w, u) if len(u) < 2 else None)

        done = finished(client, create(client, AD))

        pictures = [scene["picture"] for scene in done["videos"][0]["story"]["scenes"]]
        assert [p["source"] for p in pictures[:3]] == ["pexels", "pexels", "card"]
        assert pictures[2]["error_code"] == "picture_none"
        assert done["videos"][0]["status"] == "done"
        assert drawn.requests == 0

    def test_a_video_of_only_cards_is_not_made(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        drawn = self.use(monkeypatch, Shelf("something else"))
        (video,) = finished(client, create(client, AD))["videos"]
        assert (video["status"], video["error_code"]) == ("failed", "picture_none")
        assert all(scene["picture"] is None for scene in video["story"]["scenes"])
        assert drawn.requests == 0

    def test_a_key_that_stops_working(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shelf = Shelf()
        shelf.fails = PictureError("stock_key_invalid", "Refused.", final=True)
        drawn = self.use(monkeypatch, shelf)
        (video,) = finished(client, create(client, AD))["videos"]
        assert (video["status"], video["error_code"]) == ("failed", "stock_key_invalid")
        assert drawn.requests == 0

    def test_the_text_over_a_picture_can_be_changed(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.use(monkeypatch, Shelf())
        done = finished(client, create(client, AD))
        (video,) = done["videos"]
        scenes = [{k: s[k] for k in ("id", "text", "wish")} for s in video["story"]["scenes"]]
        scenes[-1]["title"] = "Something else"
        answer = client.patch(
            f"/api/create/{done['id']}/videos/{video['id']}", json={"scenes": scenes}
        )
        (changed,) = answer.json()["videos"]
        assert changed["outdated"]
        assert changed["story"]["scenes"][-1]["title"] == "Something else"
        assert changed["story"]["scenes"][-1]["picture"], "the picture stays"
