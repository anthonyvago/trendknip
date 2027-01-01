"""Voices from a description: costs, what is refused, keeping, and deleting."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from test_voice_services import Web, net, sound  # noqa: F401 - fixtures

from trendknip import app as app_module
from trendknip import config
from trendknip.create.model import Plan
from trendknip.create.understand import understand
from trendknip.create.voices import describe

WORDS = "A cheerful young British woman, a bit cheeky, talks fast."


@pytest.fixture
def client(
    trendknip_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    net: Web,  # noqa: F811
    sound: str,  # noqa: F811
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    net.answer(
        "/text-to-voice/design",
        {"previews": [{"generated_voice_id": f"made{n}", "audio_base_64": sound} for n in "123"]},
    )
    net.answer("/text-to-voice", {"voice_id": "keptkept1234"})
    net.answer("/v1beta/voices", {"id": "voice_abc", "sample_audio": {"data": sound}})
    net.answer("/user/subscription", {"tier": "starter", "voice_slots_used": 2, "voice_limit": 10})
    net.answer("/v2/voices", {"voices": []})
    net.answer("/shared-voices", {"voices": []})
    net.answer("/v1/voices/", {"status": "ok"})
    with make_client() as test_client:
        yield test_client


def paid(net: Web) -> list[str]:  # noqa: F811
    return [r.url.path for r in net.asked if r.method == "POST"]


def ask(client: TestClient, **changes: Any) -> Any:
    start = client.post("/api/create/voices/design/start", json={"language": "en"}).json()
    wish = {
        **{"service": "elevenlabs", "description": WORDS, "language": "en"},
        **{"text": start["text"], "accepted": True},
    }
    return client.post("/api/create/voices/design", json={**wish, **changes})


def code_of(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def test_three_to_hear_paid_once_and_one_to_keep(
    client: TestClient,
    net: Web,  # noqa: F811
) -> None:
    start = client.post("/api/create/voices/design/start", json={"language": "en"}).json()
    eleven = start["services"][0]
    assert (eleven["id"], eleven["ready"], eleven["previews"]) == ("elevenlabs", True, 3)
    assert eleven["cost"] == pytest.approx(len(start["text"]) * 0.08 / 1000, abs=0.0001)
    assert eleven["places"] == {"used": 2, "total": 10}
    assert 100 <= len(start["text"]) <= 300

    assert code_of(ask(client, accepted=False)) == (409, "costs_money")
    assert paid(net) == []

    previews = ask(client).json()
    assert len(previews) == 3
    assert client.get(previews[1]["sample_url"]).status_code == 200
    # The same again, also without a yes: it was paid already.
    assert [one["id"] for one in ask(client, accepted=False).json()] == [p["id"] for p in previews]
    assert paid(net) == ["/v1/text-to-voice/design"]
    assert code_of(ask(client, accepted=False, turn=1)) == (409, "costs_money")

    keep = {"preview_id": previews[1]["id"], "name": "Cheeky"}
    made = client.post("/api/create/voices/made", json=keep).json()
    assert client.post("/api/create/voices/made", json=keep).json()["id"] == made["id"]
    assert paid(net) == ["/v1/text-to-voice/design", "/v1/text-to-voice"]
    kept = json.loads(net.asked[-1].content) if net.asked[-1].method == "POST" else None
    assert kept is None or kept["generated_voice_id"] == "made2"

    first = client.get("/api/create/voices?language=en").json()["voices"][0]
    assert (first["id"], first["name"], first["made"]) == (
        "elevenlabs:keptkept1234",
        "Cheeky",
        True,
    )
    assert first["sample_cost"] is None
    assert client.get(first["sample_url"]).status_code == 200


def test_rename_and_delete(
    client: TestClient,
    net: Web,  # noqa: F811
) -> None:
    preview = ask(client).json()[0]["id"]
    made = client.post("/api/create/voices/made", json={"preview_id": preview, "name": "A"}).json()
    url = f"/api/create/voices/made/{made['id']}"
    assert client.patch(url, json={"name": "B"}).json()["voice"]["name"] == "B"
    voice_id = made["voice"]["id"]
    chosen = {"voices": {"en": voice_id}, "favourite_voices": [voice_id]}
    client.put("/api/settings", json={"create": chosen})

    assert client.delete(url).status_code == 204

    assert ("DELETE", "/v1/voices/keptkept1234") in [(r.method, r.url.path) for r in net.asked]
    assert client.get("/api/create/voices/made").json() == []
    create = config.load().create
    assert (create.voices.en, create.favourite_voices) == (None, [])


def test_google_makes_one_and_keeps_it(
    client: TestClient,
    net: Web,  # noqa: F811
) -> None:
    (preview,) = ask(client, service="gemini").json()
    asked = json.loads(net.asked[-1].content)
    assert asked["voice"]["prompted"] == {"input": WORDS}
    keep = {"preview_id": preview["id"], "name": "Warm"}
    made = client.post("/api/create/voices/made", json=keep).json()
    assert made["voice"]["id"] == "gemini:voice_abc"
    assert paid(net) == ["/v1beta/voices"]


def test_no_place_left(
    client: TestClient,
    net: Web,  # noqa: F811
) -> None:
    preview = ask(client).json()[0]["id"]
    net.answers.pop("/text-to-voice")
    net.answer("/text-to-voice", {"detail": {"status": "voice_limit_reached"}}, 400)
    response = client.post("/api/create/voices/made", json={"preview_id": preview, "name": "A"})
    assert code_of(response) == (502, "voice_places_full")
    assert client.get("/api/create/voices/made").json() == []


def test_without_a_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in ("web", "elevenlabs", "gemini"):
        monkeypatch.setattr(f"trendknip.create.voices.{module}.key_of", lambda name: None)
    start = client.post("/api/create/voices/design/start", json={"language": "nl"}).json()
    assert [(s["ready"], s["error_code"]) for s in start["services"]] == [
        (False, "voice_no_key"),
        (False, "voice_no_key"),
    ]
    assert len(start["description"]) > 20
    assert code_of(ask(client)) == (502, "voice_no_key")


@pytest.mark.parametrize(
    "text",
    [
        "Sounds exactly like Morgan Freeman, slow and deep.",
        "A voice like Jan de Vries, warm and a bit hoarse.",
        "de stem van taylor swift, vrolijk en jong",
        "Clone the voice of my neighbour, she talks slowly.",
        "Een stem die klinkt als mijn moeder, rustig en zacht.",
        "Doe een bekende Nederlander na, met veel energie.",
        "Gewoon de stem van een bekende presentator nadoen.",
    ],
)
def test_no_voice_of_a_real_person(
    client: TestClient,
    net: Web,  # noqa: F811
    text: str,
) -> None:
    assert code_of(ask(client, description=text)) == (422, "voice_real_person")
    assert paid(net) == []


@pytest.mark.parametrize(
    "text",
    [
        WORDS,
        "An old man with a Northern Irish accent. Talks to a friend, slowly.",
        "A New York taxi driver in his fifties, loud and funny.",
        "Een vrolijke jonge Vlaamse vrouw, een beetje brutaal, praat snel.",
        "Young. Scottish. Tells a story as if a friend sits next to her.",
        *(text for texts in describe._PROPOSALS.values() for text in texts.values()),
    ],
)
def test_other_descriptions_are_fine(text: str) -> None:
    assert describe.refusal(text) is None


def test_the_length_of_a_description() -> None:
    assert describe.refusal("warm") == "voice_description_length"
    assert describe.refusal("warm " * 200) == "voice_description_length"


def test_a_description_that_fits_the_prompt() -> None:
    def proposed(prompt: str, kind: str = "any") -> str:
        plan = understand(prompt)
        return describe.propose(plan, kind, plan.language)

    assert "friendly" in proposed('an ad for my bakery "Sweet Corner", we bake bread')
    assert "low" in proposed("a horror story about a lift")
    assert "lage" in proposed("een eng verhaal over een lift")
    assert describe.propose(Plan(subject="sharks"), "facts", "en") != proposed("a Roblox story")


def test_the_preview_says_the_story_of_the_user() -> None:
    told = [
        "The door was open.",
        "Nobody had been there for a year, and still it was warm.",
        "x" * 60,
    ]
    text = describe.preview_text(told, "en")
    assert text.startswith("The door was open. Nobody")
    assert describe.LEAST_TEXT <= len(text) <= describe.MOST_TEXT
    assert describe.preview_text(["Short."], "nl").startswith("De deur")


def test_a_natural_voice_is_the_first_choice(
    client: TestClient,
    net: Web,  # noqa: F811
) -> None:
    told = "My own story is about a door that nobody opened. Then somebody did."
    creation = client.post("/api/create", json={"prompt": "", "stories": [told]}).json()
    voice = creation["options"]["voice"]
    assert voice["id"].startswith("gemini:")
    assert voice["name"]
