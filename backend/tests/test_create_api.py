"""From a prompt to clips, through the API. The AI, the pictures, and the voice are fakes."""

from __future__ import annotations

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
from media_files import frame_at, loudness_of
from robot_voice import Robot

from trendknip import app as app_module
from trendknip import config, paths
from trendknip.api.create import SAMPLES
from trendknip.create import assemble
from trendknip.create.maker import maker
from trendknip.create.model import Picture
from trendknip.create.pictures.base import Fetch, PictureError, SourceState, Wish
from trendknip.create.voices.base import ServiceState, Voice, VoiceError, Wanted
from trendknip.db import store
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


class TestCosts:
    @pytest.fixture
    def paid(self) -> FakePictures:
        return FakePictures("ai_image", costs=True, synthetic=True)

    @pytest.fixture
    def pictures(self) -> FakePictures:
        return FakePictures()

    def start(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch, *sources: FakePictures
    ) -> dict[str, Any]:
        install(monkeypatch, *sources)
        creation = create(client, options={"pictures": ["ai_image"]})
        return wait(client, creation, lambda c: c["status"] == "asks")

    def test_nothing_is_bought_without_an_answer(
        self,
        client: TestClient,
        monkeypatch: pytest.MonkeyPatch,
        paid: FakePictures,
        pictures: FakePictures,
    ) -> None:
        asks = self.start(client, monkeypatch, paid, pictures)
        assert asks["cost"]["amount"] == pytest.approx(0.7)
        assert paid.requests == 0

        post(client, asks, "cost", accepted=False)
        done = finished(client, asks)

        assert done["options"]["pictures"] == ["drawn"]
        assert paid.requests == 0
        assert done["videos"][0]["disclose"] is False

    def test_a_yes_counts_for_what_it_named(
        self,
        client: TestClient,
        monkeypatch: pytest.MonkeyPatch,
        paid: FakePictures,
        pictures: FakePictures,
    ) -> None:
        asks = self.start(client, monkeypatch, paid, pictures)
        assert asks["cost"]["items"] == [
            {
                "source": "ai_image",
                "count": 7,
                "unit": "pictures",
                "amount": pytest.approx(0.7),
            }
        ]
        post(client, asks, "cost", accepted=True)
        done = finished(client, asks)
        assert paid.requests == 7
        assert done["videos"][0]["disclose"] is True
        video = done["videos"][0]

        # Making it again needs no new picture, so nothing is asked.
        post(client, done, f"videos/{video['id']}/make")
        assert finished(client, done)["status"] == "done"

        for ask, count in (
            ("videos", 7),  # one more video
            (f"videos/{video['id']}/rewrite", 7),
        ):
            assert post(client, done, ask).status_code == 200
            again = wait(client, done, lambda c: c["status"] == "asks")
            assert again["cost"]["items"][0]["count"] == count
            assert paid.requests == 7
            post(client, done, "cancel")

        self.finish_everything(client, done)
        story = client.get(f"/api/create/{done['id']}").json()["videos"][0]["story"]
        path = f"videos/{video['id']}/scenes/{story['scenes'][0]['id']}/picture"
        before = paid.requests
        assert before == 21
        assert post(client, done, path, source="ai_image").status_code == 200
        one = wait(client, done, lambda c: c["status"] == "asks")
        assert one["cost"]["items"][0]["count"] == 1
        assert paid.requests == before
        post(client, done, "cost", accepted=True)
        finished(client, done)
        assert paid.requests == before + 1

    def finish_everything(self, client: TestClient, creation: dict[str, Any]) -> None:
        post(client, creation, "resume")
        wait(client, creation, lambda c: c["status"] == "asks")
        post(client, creation, "cost", accepted=True)
        assert finished(client, creation)["status"] == "done"

    def test_a_request_that_fails_is_used_up(
        self,
        client: TestClient,
        monkeypatch: pytest.MonkeyPatch,
        paid: FakePictures,
        pictures: FakePictures,
    ) -> None:
        paid.fails = PictureError("ai_unreachable", "no")
        asks = self.start(client, monkeypatch, paid, pictures)
        post(client, asks, "cost", accepted=True)
        done = finished(client, asks)
        assert paid.requests == 7
        assert len(pictures.wishes) == 7
        video = done["videos"][0]
        scene = video["story"]["scenes"][0]["id"]

        # A paid picture that the user chose themselves is not replaced by a drawn one.
        post(client, done, f"videos/{video['id']}/scenes/{scene}/picture", source="ai_image")
        wait(client, done, lambda c: c["status"] == "asks")
        post(client, done, "cost", accepted=True)
        failed = finished(client, done)["videos"][0]
        assert (failed["status"], failed["error_code"]) == ("failed", "ai_unreachable")
        assert paid.requests == 8

        post(client, done, f"videos/{video['id']}/make")
        wait(client, done, lambda c: c["status"] == "asks")
        assert paid.requests == 8
        # Saying no gives that scene a free picture.
        post(client, done, "cost", accepted=False)
        assert finished(client, done)["videos"][0]["status"] == "done"
        assert paid.requests == 8

    def test_a_restart_does_not_forget_what_was_accepted_or_not(
        self,
        client: TestClient,
        monkeypatch: pytest.MonkeyPatch,
        paid: FakePictures,
        pictures: FakePictures,
    ) -> None:
        asks = self.start(client, monkeypatch, paid, pictures)
        maker.stop()
        maker.start()
        assert client.get(f"/api/create/{asks['id']}").json()["status"] == "asks"

        paid.wait = threading.Event()
        post(client, asks, "cost", accepted=True)
        wait(client, asks, lambda c: paid.requests == 2)
        stopping = threading.Thread(target=maker.stop)
        stopping.start()
        paid.wait.set()
        stopping.join()
        maker.start()

        # The one that was cut off had been sent, so one more has to be agreed to.
        after = wait(client, asks, lambda c: c["status"] != "working")
        assert paid.requests <= 7
        if after["status"] == "asks":
            assert after["cost"]["items"][0]["count"] == 1


class PaidVoice:
    """A company that reads out, and counts what it would send a bill for."""

    id = "gemini"
    price_per_1000 = 0.03

    def __init__(self, robot: Robot) -> None:
        self.robot = robot
        self.characters = 0
        self.fails = False

    def state(self) -> ServiceState:
        return ServiceState(True)

    def find(self, wanted: Wanted) -> list[Voice]:
        return [Voice("gemini:Kore", "Kore", wanted.language, "f")]

    def say(self, text: str, voice: Voice, target: Path, cancelled: Callable[[], bool]) -> None:
        self.characters += len(text)
        if self.fails:
            raise VoiceError("no", "voice_offline")
        self.robot.say(text, voice, target, cancelled)


class TestAnotherVoice:
    @pytest.fixture
    def company(self, robot: Robot, monkeypatch: pytest.MonkeyPatch) -> PaidVoice:
        company = PaidVoice(robot)
        monkeypatch.setattr("trendknip.create.voices.registry.SERVICES", [company])
        return company

    def test_everything_but_the_voice_stays_and_a_yes_covers_it(
        self,
        client: TestClient,
        writer: FakeWriter,
        company: PaidVoice,
        pictures: FakePictures,
    ) -> None:
        done = finished(client, create(client, options={"voice": {"kind": "computer"}}))
        video = done["videos"][0]
        assert (video["voice"]["source"], video["can_undo_voice"]) == ("system", False)
        url = f"/api/clips/{video['clip_id']}"
        clip = client.get(f"/api/jobs/{done['job_id']}/clips").json()[0]
        edit = {"word_edits": {str(clip["start_word"] + 1): "HEARD"}, "title": "My title"}
        client.patch(url, json={**edit, "caption_style": "boxed"})
        drawn = len(pictures.wishes)
        speak = f"videos/{video['id']}/speak"

        assert post(client, done, speak, voice={"id": "gemini:Kore"}).status_code == 200
        asks = wait(client, done, lambda c: c["status"] == "asks")

        length = sum(len(s["text"]) for s in video["story"]["scenes"])
        (item,) = asks["cost"]["items"]
        assert (item["source"], item["unit"], item["count"]) == ("gemini", "characters", length)
        assert company.characters == 0

        post(client, done, "cost", accepted=True)
        spoken = finished(client, done)["videos"][0]
        assert company.characters == length
        assert spoken["voice"]["id"] == "gemini:Kore"
        assert spoken["story"]["title"] == video["story"]["title"]
        assert len(pictures.wishes) == drawn
        (after,) = client.get(f"/api/jobs/{done['job_id']}/clips").json()
        assert (after["title"], after["caption_style"]) == ("My title", "boxed")
        assert after["word_edits"] == {str(after["start_word"] + 1): "HEARD"}
        assert after["start_word"] > clip["start_word"]

        # Back and forth is free: everything that was said is still there.
        for voice in ("system", "gemini"):
            assert post(client, done, f"{speak}/undo").status_code == 200
            back = finished(client, done)["videos"][0]
            assert back["voice"]["source"] == voice
        assert company.characters == length

    def test_the_first_choice_asks_and_a_no_takes_that_of_the_computer(
        self, client: TestClient, writer: FakeWriter, company: PaidVoice
    ) -> None:
        asks = wait(client, create(client), lambda c: c["status"] == "asks")
        assert asks["options"]["voice"]["id"] == "gemini:Kore"
        post(client, asks, "cost", accepted=False)
        done = finished(client, asks)
        assert (done["status"], done["videos"][0]["voice"]["source"]) == ("done", "system")
        assert company.characters == 0

    def test_no_goes_back_and_a_failure_is_used_up(
        self, client: TestClient, writer: FakeWriter, company: PaidVoice
    ) -> None:
        done = finished(client, create(client, options={"voice": {"kind": "computer"}}))
        video = done["videos"][0]
        speak = f"videos/{video['id']}/speak"
        post(client, done, speak, voice={"id": "gemini:Kore"})
        wait(client, done, lambda c: c["status"] == "asks")
        post(client, done, "cost", accepted=False)
        kept = finished(client, done)["videos"][0]
        assert (kept["status"], kept["voice"]["source"]) == ("done", "system")
        assert company.characters == 0

        company.fails = True
        post(client, done, speak, voice={"id": "gemini:Kore"})
        wait(client, done, lambda c: c["status"] == "asks")
        post(client, done, "cost", accepted=True)
        failed = finished(client, done)["videos"][0]
        assert failed["error_code"] == "voice_offline"
        asked = company.characters
        post(client, done, f"videos/{video['id']}/make")
        wait(client, done, lambda c: c["status"] == "asks")
        assert company.characters == asked

    def test_a_sample_that_costs_money_needs_a_yes(
        self, client: TestClient, company: PaidVoice
    ) -> None:
        listed = client.get("/api/create/voices?language=en").json()
        paid = next(voice for voice in listed["voices"] if voice["paid"])
        assert (paid["sample_url"], paid["sample_cost"]) == (None, 0.002)
        assert client.get("/media/create/sample/en/gemini:Kore").status_code != 200
        sample = {"voice_id": "gemini:Kore", "language": "en"}
        response = client.post("/api/create/voices/sample", json=sample)
        assert error_of(response) == (409, "costs_money")
        assert company.characters == 0
        for _ in range(2):
            response = client.post("/api/create/voices/sample", json={**sample, "accepted": True})
            assert client.get(response.json()["sample_url"]).status_code == 200
        assert company.characters == len(SAMPLES["en"])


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

    def test_without_a_voice(
        self, client: TestClient, writer: FakeWriter, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("trendknip.create.voices.registry.ENGINES", [])
        response = client.post("/api/create", json={"prompt": "a story about a submarine"})
        assert error_of(response) == (409, "voice_none")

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

    def test_video_of_an_ai_asks_first_and_shows_what_was_refused(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        paid = Shelf(name="ai_video", costs=True, synthetic=True)
        drawn = self.use(monkeypatch, paid)
        options = {"voice": {"kind": "computer"}, "pictures": ["ai_video", "drawn"]}

        asks = finished(client, create(client, AD, options=options))
        assert asks["status"] == "asks"
        assert paid.requests == 0
        count = asks["cost"]["items"][0]["count"]
        assert count == len(asks["videos"][0]["story"]["scenes"])

        fetch = paid.fetch

        def refuse_the_second(picture: Picture, wish: Wish, to: Fetch) -> Path:
            if wish.scene == 1:
                paid.requests += 1
                raise PictureError("picture_refused", "No.")
            return fetch(picture, wish, to)

        monkeypatch.setattr(paid, "fetch", refuse_the_second)
        post(client, asks, "cost", accepted=True)
        (video,) = finished(client, asks)["videos"]

        assert video["status"] == "done", video["error_code"]
        assert video["disclose"]
        assert paid.requests == count
        second = video["story"]["scenes"][1]["picture"]
        assert (second["source"], second["error_code"]) == ("card", "picture_refused")
        assert drawn.requests == 0

    def test_a_failed_request_is_not_repeated(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        paid = Shelf(name="ai_video", costs=True, synthetic=True)
        self.use(monkeypatch, paid)
        options = {"voice": {"kind": "computer"}, "pictures": ["ai_video"]}
        asks = finished(client, create(client, AD, options=options))
        paid.fails = PictureError("ai_unreachable", "No answer.")
        post(client, asks, "cost", accepted=True)
        done = finished(client, asks)
        assert done["videos"][0]["error_code"] == "ai_unreachable"
        texts = [[x["text"] for x in c["videos"][0]["story"]["scenes"]] for c in (asks, done)]
        assert texts[0] == texts[1], "another story than the one that was agreed to"
        assert paid.requests == 1

        post(client, done, "resume")
        assert finished(client, done)["status"] == "asks"
        assert paid.requests == 1

    def test_a_no_does_not_make_it_drawn(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        drawn = self.use(monkeypatch, Shelf(name="ai_video", costs=True, synthetic=True))
        options = {"voice": {"kind": "computer"}, "pictures": ["ai_video"]}
        asks = finished(client, create(client, AD, options=options))
        post(client, asks, "cost", accepted=False)
        (video,) = finished(client, asks)["videos"]
        assert (video["status"], video["error_code"]) == ("failed", "pictures_missing")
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
