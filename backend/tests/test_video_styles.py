"""Styles for videos: the fixed ones, and those of the user."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fake_comfyui import SECRET_IN_FILE, FakeComfyUI
from fake_http import Reply, Request, serve
from fastapi.testclient import TestClient
from generate_fixtures import client, comfy, create, until, until_status

from trendknip.db import schema, store, styles_store
from trendknip.db.migrations import generations, local_voices
from trendknip.db.styles_store import OwnStyle
from trendknip.generate import style_writer, styles

__all__ = ["client", "comfy"]


def style_of(client: TestClient, style_id: str) -> dict[str, Any]:
    return next(s for s in client.get("/api/generate/styles").json() if s["id"] == style_id)


def create_style(client: TestClient, idea: str = "Waterverf", *, use_ai: bool = False) -> str:
    answer = client.post("/api/generate/styles", json={"idea": idea, "use_ai": use_ai})
    assert answer.status_code == 201, answer.text
    return str(answer.json()["id"])


def until_pictures(client: TestClient, style_id: str) -> dict[str, Any]:
    until(lambda: (s := style_of(client, style_id))["pictures"] and not s["work"])
    return style_of(client, style_id)


def text_sent_last(comfy: FakeComfyUI) -> str:
    return str(list(comfy.work.values())[-1]["wanted"]["inputs"]["text"])


class TestStyles:
    def test_four_fixed_ones(self, client: TestClient) -> None:
        found = client.get("/api/generate/styles").json()
        assert [s["id"] for s in found] == ["animation", "blocks", "nineties", "modern"]
        assert all(s["fixed"] and s["look"] and not s["pictures"] for s in found)
        # Names of others are not ours to use.
        assert not any(name in str(found).lower() for name in ("roblox", "lego", "minecraft"))

    def test_an_own_style(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.automatic = True
        style = create_style(client, "Soft watercolour")
        made = until_pictures(client, style)
        assert len(made["pictures"]) == 3
        assert made["name"] == made["look"] == "Soft watercolour"
        assert made["written_by"] == "user"
        (job,) = comfy.work.values()
        assert job["empty"]["inputs"]["length"] == 1
        assert job["wanted-3"]["inputs"]["text"].startswith("Soft watercolour. A fox")
        # Three different pictures, without what ComfyUI wrote in them.
        pictures = [client.get(url) for url in made["pictures"]]
        assert all(p.headers["content-type"] == "image/jpeg" for p in pictures)
        assert len({p.content for p in pictures}) == 3
        assert not any(SECRET_IN_FILE.encode() in p.content for p in pictures)
        # It is no video, and no project.
        assert client.get("/api/generate").json() == []
        assert store.list_sources() == []

        video = create(client, style_id=style)
        until_status(client, video, "done")
        assert text_sent_last(comfy).startswith("Soft watercolour. ")

    def test_changing_and_deleting(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.automatic = True
        style = create_style(client)
        address = f"/api/generate/styles/{style}"
        before = until_pictures(client, style)["pictures"]
        changed = client.patch(address, json={"name": "Nat", "look": "wet paint"}).json()
        assert (changed["name"], changed["look"]) == ("Nat", "wet paint")
        assert client.patch(address, json={"name": " "}).status_code == 422
        assert client.post(f"{address}/pictures").status_code == 201
        after = until_pictures(client, style)["pictures"]
        assert len(after) == 3
        assert not {url.split("?")[0] for url in before} & {url.split("?")[0] for url in after}

        assert client.delete(address).status_code == 204
        assert len(client.get("/api/generate/styles").json()) == 4
        assert not styles.folder(style).exists()
        assert client.get(after[0]).status_code == 404
        gone = client.post("/api/generate", json={"style_id": style, "prompt": "A fox"})
        assert gone.status_code == 404

    def test_a_video_keeps_the_style_it_was_asked_with(
        self, client: TestClient, comfy: FakeComfyUI
    ) -> None:
        create(client)
        until(lambda: comfy.jobs)
        style = styles_store.add(OwnStyle("A", "a", "first look", "user"))
        video = create(client, style_id=style.id)
        client.delete(f"/api/generate/styles/{style.id}")
        comfy.automatic = True
        until_status(client, video, "done")
        assert text_sent_last(comfy).startswith("first look. ")

    def test_pictures_for_a_fixed_style(self, client: TestClient, comfy: FakeComfyUI) -> None:
        comfy.automatic = True
        assert client.post("/api/generate/styles/blocks/pictures").status_code == 201
        assert len(until_pictures(client, "blocks")["pictures"]) == 3
        assert client.delete("/api/generate/styles/blocks/pictures").status_code == 204
        assert style_of(client, "blocks")["pictures"] == []
        for method, path in (("DELETE", "blocks"), ("PATCH", "blocks"), ("DELETE", "nope")):
            answer = client.request(method, f"/api/generate/styles/{path}", json={"name": "x"})
            assert answer.status_code == 404
        assert client.post("/api/generate/styles/..%2F..%2Fmedia/pictures").status_code == 404

    def test_pictures_that_fail(self, client: TestClient, comfy: FakeComfyUI) -> None:
        style = create_style(client)
        address = f"/api/generate/styles/{style}"
        job = until(lambda: comfy.jobs and comfy.only_job())
        again = client.post(f"{address}/pictures")
        assert again.json()["detail"]["code"] == "generation_changed"
        assert client.delete(address).status_code == 409
        comfy.fail(job, "torch.OutOfMemoryError", "")
        until(lambda: style_of(client, style)["work"]["status"] == "failed")
        assert style_of(client, style)["work"]["error_code"] == "comfyui_memory"
        # It can be used without pictures, and tried again.
        create(client, style_id=style)
        comfy.automatic = True
        client.post(f"{address}/pictures")
        until_pictures(client, style)


class TestStyleByAi:
    """An imitation of Ollama writes the style."""

    @pytest.fixture
    def answers(self, client: TestClient) -> Iterator[dict[str, Any]]:
        state: dict[str, Any] = {
            "content": json.dumps({"name": "Waterverf", "look": "loose watercolour, soft edges"}),
            "asked": [],
        }

        def handle(request: Request) -> Reply:
            state["asked"].append(request.body)
            if state["content"] is None:
                return Reply(500, {"error": "no memory"})
            return Reply(
                body={"message": {"content": state["content"]}, "done": True, "done_reason": "stop"}
            )

        with serve(handle) as ollama:
            own = {"ollama": {"base_url": ollama.url, "model": "small"}}
            client.put("/api/settings", json={"active_provider": "ollama", "providers": own})
            yield state

    def test_writes_the_style(
        self, client: TestClient, comfy: FakeComfyUI, answers: dict[str, Any]
    ) -> None:
        comfy.automatic = True
        made = until_pictures(client, create_style(client, "iets met verf", use_ai=True))
        assert (made["name"], made["look"]) == ("Waterverf", "loose watercolour, soft edges")
        assert (made["idea"], made["written_by"]) == ("iets met verf", "ai")
        (asked,) = answers["asked"]
        assert "iets met verf" in asked["messages"][1]["content"]
        assert set(asked["format"]["properties"]) == {"name", "look"}
        # The card can be the same as that of ComfyUI.
        assert asked["keep_alive"] == 0
        sent = next(iter(comfy.work.values()))["wanted-1"]["inputs"]["text"]
        assert sent.startswith("loose watercolour")

    @pytest.mark.parametrize("content", [None, "I cannot do that", '{"name": "x", "look": ""}'])
    def test_goes_on_without_an_answer(
        self, client: TestClient, comfy: FakeComfyUI, answers: dict[str, Any], content: str | None
    ) -> None:
        comfy.automatic = True
        answers["content"] = content
        made = until_pictures(client, create_style(client, "iets met verf", use_ai=True))
        assert (made["look"], made["written_by"]) == ("iets met verf", "failed")

    def test_needs_an_ai_the_user_agreed_to(
        self, client: TestClient, answers: dict[str, Any]
    ) -> None:
        elsewhere = {"ollama": {"base_url": "http://192.168.1.9:11434", "model": "small"}}
        for change in (
            {"active_provider": "quick"},
            {"active_provider": "ollama", "providers": elsewhere},
        ):
            client.put("/api/settings", json=change)
            answer = client.post("/api/generate/styles", json={"idea": "verf", "use_ai": True})
            assert answer.json()["detail"]["code"] == "style_ai_not_ready"
        assert answers["asked"] == []

    def test_reads_what_small_models_write(self) -> None:
        found = style_writer.parse({"name": " Ink ", "look": "black ink on rough paper"})
        assert found == style_writer.Written("Ink", "black ink on rough paper")
        long = {"name": "n" * 99, "look": "l" * 999}
        assert len(style_writer.parse(long).name) == 40
        assert len(style_writer.parse(long).look) == 600


def test_data_of_version_0_2_1_is_kept() -> None:
    """That version was released with 29 changes of the database, so this one comes after."""
    assert schema.MIGRATIONS.index(local_voices.SQL) + 1 == 29
    assert schema.MIGRATIONS.index(generations.SQL) + 1 == 30
