"""Voices of companies: what is asked, what is left out, and that nothing is paid unasked."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from media_files import run_ffmpeg

from trendknip import config
from trendknip.create.voices import registry, web
from trendknip.create.voices.base import ServiceState, Voice, VoiceError, Wanted
from trendknip.create.voices.elevenlabs import SAMPLE_HOSTS, ElevenLabs
from trendknip.create.voices.gemini import Gemini

ACTOR = {
    "voice_id": "abcdefgh12345678",
    "public_owner_id": "0123456789abcdef0123",
    "name": "Noa - Warm storyteller",
    "category": "professional",
    "gender": "female",
    "age": "middle_aged",
    "accent": "flemish",
    "descriptive": "warm",
    "use_case": "narrative_story",
    "preview_url": "https://storage.googleapis.com/x.mp3",
}
OWN = {
    "voice_id": "ownownown1234567",
    "name": "George",
    "labels": {"gender": "male", "age": "old", "accent": "british", "descriptive": "deep"},
}


class Web:
    """Answers instead of the internet, and remembers what was asked."""

    def __init__(self) -> None:
        self.asked: list[httpx.Request] = []
        self.answers: dict[str, Callable[[], httpx.Response]] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        for path, answer in self.answers.items():
            if path in request.url.path:
                return answer()
        return httpx.Response(404, json={})

    def answer(self, path: str, content: Any, status: int = 200) -> None:
        self.answers[path] = lambda: httpx.Response(status, json=content)


@pytest.fixture
def net(monkeypatch: pytest.MonkeyPatch) -> Web:
    net, real = Web(), httpx.Client
    monkeypatch.setattr(
        web.httpx, "Client", lambda **kw: real(**kw, transport=httpx.MockTransport(net))
    )
    monkeypatch.setattr(web, "key_of", lambda name: f"key of {name}")
    for module in ("elevenlabs", "gemini"):
        monkeypatch.setattr(f"trendknip.create.voices.{module}.key_of", web.key_of)
    return net


@pytest.fixture
def sound(tmp_path: Path) -> str:
    run_ffmpeg("-f", "lavfi", "-i", "sine=d=0.5", str(tmp_path / "x.mp3"))
    return base64.b64encode((tmp_path / "x.mp3").read_bytes()).decode()


def test_a_key_only_goes_to_the_service_itself(
    trendknip_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "get_secret", lambda name, address: "k")
    assert web.key_of("gemini") == "k"

    def elsewhere(settings: config.Settings) -> config.Settings:
        settings.providers["gemini"].base_url = "https://elsewhere.example"
        return settings

    config.update(elsewhere)
    assert web.key_of("gemini") is None


class TestElevenLabs:
    @pytest.fixture
    def service(self, net: Web) -> ElevenLabs:
        net.answer("/user/subscription", {"tier": "starter"})
        net.answer("/v2/voices", {"voices": [OWN]})
        net.answer(
            "/shared-voices",
            {
                "voices": [
                    ACTOR,
                    {**ACTOR, "voice_id": "famousfamous1234", "category": "famous"},
                    {**ACTOR, "voice_id": "clonedcloned1234", "category": "cloned"},
                    {**ACTOR, "voice_id": "costlycostly1234", "rate": 2.0},
                    "nonsense",
                ]
            },
        )
        return ElevenLabs()

    def test_only_ready_made_voices_at_the_usual_price(self, service: ElevenLabs) -> None:
        actor, own = service.find(Wanted("nl"))
        assert actor.id == "elevenlabs:abcdefgh12345678/0123456789abcdef0123"
        assert (actor.name, actor.gender, actor.age) == ("Noa", "f", "middle")
        assert actor.styles == ("warm", "narrative story")
        assert (own.name, own.gender, own.accent) == ("George", "m", "british")

    def test_a_free_plan_has_no_library(self, service: ElevenLabs, net: Web) -> None:
        net.answer("/user/subscription", {"tier": "free"})
        assert service.state().plan == "free"
        assert [voice.name for voice in service.find(Wanted("en"))] == ["George"]

    def test_speaking(self, service: ElevenLabs, net: Web, sound: str, tmp_path: Path) -> None:
        net.answer("/text-to-speech/", {"audio_base64": sound})
        voice = Voice("elevenlabs:ownownown1234567", "George", "nl")
        service.say("Hallo.", voice, tmp_path / "a.wav", lambda: False)
        (request,) = net.asked
        assert request.headers["xi-api-key"] == "key of elevenlabs_api_key"
        content = json.loads(request.content)
        assert (content["text"], content["language_code"]) == ("Hallo.", "nl")
        assert (tmp_path / "a.wav").stat().st_size > 100

    @pytest.mark.parametrize(
        ("status", "code", "expected"),
        [
            (401, "invalid_api_key", "voice_key_invalid"),
            (402, "insufficient_credits", "voice_limit"),
            (403, "subscription_required", "voice_not_in_plan"),
            (500, "", "voice_offline"),
        ],
    )
    def test_refused_and_never_asked_twice(
        self, net: Web, tmp_path: Path, status: int, code: str, expected: str
    ) -> None:
        net.answer("/text-to-speech/", {"detail": {"code": code}}, status)
        voice = Voice("elevenlabs:ownownown1234567", "George", "en")
        with pytest.raises(VoiceError) as error:
            ElevenLabs().say("Hi.", voice, tmp_path / "a.wav", lambda: False)
        assert error.value.code == expected
        assert len(net.asked) == 1

    def test_a_strange_id_is_never_part_of_an_address(self, net: Web, tmp_path: Path) -> None:
        voice = Voice("elevenlabs:../../v1/user", "", "en")
        with pytest.raises(VoiceError):
            ElevenLabs().say("Hi.", voice, tmp_path / "a.wav", lambda: False)
        assert net.asked == []


def test_gemini_speaks(net: Web, sound: str, tmp_path: Path) -> None:
    block = {"type": "audio", "data": sound}
    net.answer("/interactions", {"steps": [{"type": "model_output", "content": [block]}]})
    voice = Voice("gemini:Kore", "Kore", "nl")
    Gemini().say("Hallo.", voice, tmp_path / "a.wav", lambda: False)
    content = json.loads(net.asked[0].content)
    assert content["generation_config"]["speech_config"] == [{"voice": "Kore"}]
    assert net.asked[0].headers["x-goog-api-key"] == "key of gemini"

    net.answer("/interactions", {"steps": []})
    with pytest.raises(VoiceError) as error:
        Gemini().say("Hallo.", voice, tmp_path / "b.wav", lambda: False)
    assert error.value.code == "voice_refused"


def test_gemini_has_thirty_voices(net: Web) -> None:
    found = Gemini().find(Wanted("en"))
    assert len({voice.id for voice in found}) == 30
    assert {voice.gender for voice in Gemini().find(Wanted("en", gender="f"))} == {"f"}


@pytest.mark.parametrize(
    "address", ["http://storage.googleapis.com/x", "https://evil.example/x", "https://10.0.0.1/x"]
)
def test_a_sample_from_elsewhere_is_not_fetched(net: Web, tmp_path: Path, address: str) -> None:
    with pytest.raises(VoiceError):
        web.sample(address, SAMPLE_HOSTS, tmp_path / "x")
    assert net.asked == []


def test_the_first_ten_differ_and_the_favourite_goes_first(
    initialised_db: int, net: Web, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Here:
        id = "system"

        def voices(self) -> list[Voice]:
            return [Voice("system:David", "David", "en", "m")]

    monkeypatch.setattr(registry, "ENGINES", [Here()])
    monkeypatch.setattr(registry, "SERVICES", [Gemini()])
    found, states = registry.search(Wanted("en"))
    assert states["gemini"] == ServiceState(True)

    ten = registry.varied(found, 10, tone="scary", favourites=["gemini:Kore"])

    assert ten[0].id == "gemini:Kore"
    assert 4 <= sum(voice.gender == "f" for voice in ten) <= 6
    assert len({voice.styles for voice in ten}) >= 8
    assert "system:David" not in {voice.id for voice in ten}
    assert registry.varied(found, 100)[-1].id == "system:David"
