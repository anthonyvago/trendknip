"""Voices of Google: what is asked, and what the app does with a refusal."""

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
from trendknip.create.voices.gemini import Gemini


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
    monkeypatch.setattr("trendknip.create.voices.gemini.key_of", web.key_of)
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


@pytest.mark.parametrize(
    ("status", "text", "expected"),
    [
        (400, "API_KEY_INVALID", "voice_key_invalid"),
        (429, "RESOURCE_EXHAUSTED", "voice_limit"),
        (403, "Quota exceeded", "voice_limit"),
        (500, "", "voice_offline"),
    ],
)
def test_refused_and_never_asked_twice(
    net: Web, tmp_path: Path, status: int, text: str, expected: str
) -> None:
    net.answer("/interactions", {"error": {"message": text}}, status)
    with pytest.raises(VoiceError) as error:
        Gemini().say("Hi.", Voice("gemini:Kore", "Kore", "en"), tmp_path / "a.wav", lambda: False)
    assert error.value.code == expected
    assert len(net.asked) == 1


def test_gemini_speaks(net: Web, sound: str, tmp_path: Path) -> None:
    block = {"type": "audio", "data": sound}
    net.answer("/interactions", {"steps": [{"type": "model_output", "content": [block]}]})
    voice = Voice("gemini:Kore", "Kore", "nl")
    Gemini().say("Hallo.", voice, tmp_path / "a.wav", lambda: False)
    content = json.loads(net.asked[0].content)
    assert content["model"] == "gemini-3.8-flash-tts"  # the one with a free tier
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
