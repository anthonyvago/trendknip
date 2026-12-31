"""AI pictures with the user's own key, with imitations of both services."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import FakeKeyring
from media_files import run_ffmpeg

from trendknip import config
from trendknip.create.look import Character
from trendknip.create.model import Picture
from trendknip.create.pictures import ai, web
from trendknip.create.pictures.ai import AiImage
from trendknip.create.pictures.base import Fetch, PictureError, Wish

KEY = "sk-imitated-1234567890"
WISH = Wish("A Roblox boy opens a green door", "secret subject", 4, "secret words", 0, 0, 1)


class Services:
    def __init__(self, picture: bytes) -> None:
        self.data = base64.b64encode(picture).decode()
        self.asked: list[httpx.Request] = []
        self.special: Callable[[httpx.Request], httpx.Response | None] = lambda _: None

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        if special := self.special(request):
            return special
        if request.url.host == "api.openai.com":
            assert request.headers["Authorization"] == f"Bearer {KEY}"
            return httpx.Response(200, json={"data": [{"b64_json": self.data}]})
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == KEY
        image = {"type": "image", "data": self.data}
        steps = [{"type": "thought"}, {"type": "model_output", "content": [image]}]
        return httpx.Response(200, json={"id": "1", "steps": steps})

    @property
    def content(self) -> dict[str, Any]:
        content: dict[str, Any] = json.loads(self.asked[-1].content)
        return content


@pytest.fixture
def services(initialised_db: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Services:
    file = tmp_path / "picture.jpg"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc=size=90x160", "-frames:v", "1", str(file))
    fake = Services(file.read_bytes())

    def client(timeout: httpx.Timeout = web.TIMEOUT) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(fake.answer), timeout=timeout)

    keyring = FakeKeyring()
    monkeypatch.setattr(web, "client", client)
    monkeypatch.setattr(config, "_keyring", lambda: keyring)
    return fake


def give_key(*names: str) -> None:
    for name in names:
        config.set_secret(name, KEY, config.DEFAULT_ADDRESSES[name])


BOTH = pytest.mark.parametrize("service", ["openai", "gemini"])


@BOTH
def test_one_picture(services: Services, tmp_path: Path, service: str) -> None:
    give_key(service)
    source = AiImage()

    found = source.find(WISH, [])
    assert found is not None
    assert services.asked == [], "finding costs nothing"
    file = source.fetch(found, WISH, Fetch(tmp_path, "scene"))
    again = source.fetch(found, WISH, Fetch(tmp_path, "scene"))

    assert file == again
    assert len(services.asked) == 1, "paid twice for the same picture"
    assert found.credit.startswith("Pictures made with AI")
    sent = services.asked[0].content.decode()
    assert "secret" not in sent
    assert "Roblox" not in sent
    assert "opens a green door" in sent
    if service == "openai":
        assert services.content["size"] == "864x1536"
    else:
        assert services.content["response_format"]["aspect_ratio"] == "9:16"


def test_another_picture_is_a_new_one(services: Services) -> None:
    give_key("openai")
    first = AiImage().find(WISH, [])
    second = AiImage().find(WISH, [first] if first else [])

    assert first and second
    assert first.ref != second.ref


def test_the_estimate(services: Services) -> None:
    assert AiImage().estimate([WISH]) is None
    give_key("gemini")

    cost = AiImage().estimate([WISH] * 10)

    assert cost is not None
    assert (cost.currency, cost.amount, cost.exact, cost.items[0].count) == ("USD", 0.34, False, 10)
    give_key("openai")
    cheaper = AiImage().estimate([WISH] * 10)
    assert cheaper is not None
    assert cheaper.amount < cost.amount


def test_the_user_chooses_the_service(services: Services) -> None:
    give_key("openai", "gemini")
    settings = config.load()
    settings.create.image_service = "gemini"
    config.save(settings)

    model = ai.chosen()

    assert model is not None
    assert model.service == "gemini"


def test_another_address_never_gets_the_question(services: Services) -> None:
    give_key("openai")
    settings = config.load()
    settings.providers["openai"].base_url = "https://openrouter.example/v1"
    config.save(settings)

    assert AiImage().state().error_code == "ai_image_no_key"
    assert AiImage().find(WISH, []) is None


@BOTH
@pytest.mark.parametrize(
    ("status", "text", "code", "final"),
    [
        (401, "bad key", "ai_bad_key", True),
        (403, "Your organization must be verified", "ai_image_unverified", True),
        (429, "quota", "ai_rate_limited", True),
        (404, "no model", "ai_model_missing", True),
        (400, '{"error": {"code": "moderation_blocked"}}', "picture_refused", False),
        (400, "strange", "ai_bad_answer", False),
        (503, "busy", "ai_unreachable", False),
        (302, "", "ai_unreachable", False),
        (200, "no json", "ai_bad_answer", False),
        (200, "[]", "ai_bad_answer", False),
        (200, '{"data": [{"b64_json": "aGVsbG8="}], "steps": []}', None, False),
    ],
)
def test_refusals(
    services: Services, tmp_path: Path, service: str, status: int, text: str,
    code: str | None, final: bool, caplog: pytest.LogCaptureFixture,
) -> None:  # fmt: skip
    give_key(service)
    found = AiImage().find(WISH, [])
    assert found is not None
    services.special = lambda _: httpx.Response(status, text=text)

    with caplog.at_level("DEBUG"), pytest.raises(PictureError) as error:
        AiImage().fetch(found, WISH, Fetch(tmp_path, "scene"))

    # Words that are not a picture, or an answer of Google without one.
    expected = code or ("ai_bad_answer" if service == "openai" else "picture_refused")
    assert (error.value.code, error.value.final) == (expected, final)
    assert len(services.asked) == 1, "asking again can cost money again"
    assert KEY not in caplog.text
    assert not list(ai.folder().glob("*.jpg"))


def test_the_character_goes_along(services: Services) -> None:
    who = Character(name="My secret name", head="cap", jacket="#ff0000", bag="#00ff00")

    prompt = ai.prompt_for(replace(WISH, cast=(who,)))

    assert "a cap" in prompt
    assert "#ff0000" in prompt
    assert "secret" not in prompt


def test_a_reference_that_is_a_path(services: Services, tmp_path: Path) -> None:
    give_key("openai")
    for ref in ("openai-0-../../x", "other-0-" + "a" * 24, "openai"):
        with pytest.raises(PictureError):
            AiImage().fetch(
                Picture(source="ai_image", ref=ref, kind="image"), WISH, Fetch(tmp_path, "scene")
            )
    assert services.asked == []
