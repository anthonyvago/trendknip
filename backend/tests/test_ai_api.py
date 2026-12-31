"""Routes for AI providers and for speech models."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fake_http import Reply, serve
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config, models, system
from trendknip.db import store
from trendknip.db.models import Job, Source
from trendknip.pipeline.engines import apple_gpu


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def use(client: TestClient, provider: str, url: str) -> None:
    client.put("/api/settings", json={"providers": {provider: {"base_url": url}}})


def providers(client: TestClient) -> dict[str, Any]:
    return {entry["name"]: entry for entry in client.get("/api/ai/providers").json()}


class TestProviders:
    def test_without_keys(self, client: TestClient, no_keyring) -> None:
        use(client, "ollama", "http://127.0.0.1:9")
        found = providers(client)
        assert list(found) == ["anthropic", "openai", "gemini", "ollama"]
        for name in ("anthropic", "openai", "gemini"):
            assert found[name] == {
                "name": name,
                "requires_key": True,
                "has_key": False,
                "available": False,
                "detail_code": "no_key",
                "models": [],
            }
        assert found["ollama"]["detail_code"] == "unreachable"
        assert found["ollama"]["requires_key"] is False

    def test_ollama_with_and_without_models(self, client: TestClient, no_keyring) -> None:
        listed: list[dict[str, str]] = []
        with serve(lambda _: Reply(body={"models": listed})) as fake:
            use(client, "ollama", fake.url)
            assert providers(client)["ollama"]["detail_code"] == "no_models"
            listed.append({"name": "some:7b"})
            found = providers(client)["ollama"]
        assert found["available"] is True
        assert found["models"] == [{"id": "some:7b", "name": "some:7b"}]

    def test_ollama_models_that_run_in_the_cloud_are_left_out(
        self, client: TestClient, no_keyring
    ) -> None:
        listed: list[dict[str, Any]] = [
            {"name": "some:7b"},
            {"name": "large:cloud"},
            {"name": "large:120b-cloud"},
            {"name": "mine:latest", "remote_host": "https://ollama.com", "remote_model": "large"},
            {"name": "cloud-expert:7b"},
        ]
        with serve(lambda _: Reply(body={"models": listed})) as fake:
            use(client, "ollama", fake.url)
            found = providers(client)["ollama"]["models"]
        assert [model["id"] for model in found] == ["cloud-expert:7b", "some:7b"]

    @pytest.mark.parametrize(
        ("status", "code"),
        [(401, "bad_key"), (429, "rate_limited"), (500, "unreachable"), (418, "error")],
    )
    def test_problems(self, client: TestClient, fake_keyring, status: int, code: str) -> None:
        with serve(lambda _: Reply(status, {"error": {"message": "m"}})) as fake:
            use(client, "anthropic", fake.url)
            client.put("/api/settings/secrets/anthropic", json={"value": "sk-test"})
            found = providers(client)["anthropic"]
        assert (found["has_key"], found["available"]) == (True, False)
        assert found["detail_code"] == code

    def test_a_local_server_needs_no_key(self, client: TestClient, no_keyring) -> None:
        listed = {"object": "list", "data": [{"id": "local", "object": "model"}]}
        with serve(lambda _: Reply(body=listed)) as fake:
            use(client, "openai", fake.url)
            found = providers(client)["openai"]
        assert (found["requires_key"], found["available"]) == (False, True)

    def test_one_odd_service_does_not_hide_the_others(
        self, client: TestClient, fake_keyring
    ) -> None:
        # A key from before keys were checked, a web page, and a name that is not text.
        fake_keyring.set_password(config.KEYRING_SERVICE, "gemini", "sk-“quoted”")
        fake_keyring.set_password(config.KEYRING_SERVICE, "openai", "sk-test")
        with (
            serve(lambda _: Reply(body={"data": [{"id": None}, {"id": 3}]})) as odd,
            serve(lambda _: Reply(body=b"<html>")) as page,
        ):
            use(client, "openai", odd.url)
            use(client, "ollama", page.url)
            found = providers(client)
        assert found["gemini"]["detail_code"] == "bad_key"
        assert found["openai"]["detail_code"] == "error"
        assert found["ollama"]["detail_code"] == "not_ollama"
        assert found["anthropic"]["detail_code"] == "no_key"

    def test_impossible_keys_are_not_stored(self, client: TestClient, fake_keyring) -> None:
        response = client.put("/api/settings/secrets/openai", json={"value": "sk-é"})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "invalid_key"
        assert client.get("/api/settings").json()["keys_present"]["openai"] is False


class TestOllamaPull:
    def pull(self, client: TestClient, reply: Reply) -> list[tuple[str, dict[str, Any]]]:
        with serve(lambda _: reply) as fake:
            use(client, "ollama", fake.url)
            text = client.post("/api/ai/ollama/pull", json={"model": "some:7b"}).text
        assert fake.requests[0].body == {"model": "some:7b"}
        found = []
        for block in text.replace("\r\n", "\n").strip().split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.splitlines())
            found.append((fields["event"], json.loads(fields["data"])))
        return found

    def test_progress(self, client: TestClient) -> None:
        lines = [
            {"status": "pulling manifest"},
            {"status": "pulling abc", "total": 100, "completed": 40},
            {"status": "success"},
        ]
        body = iter([json.dumps(line).encode() + b"\n" for line in lines])
        assert self.pull(client, Reply(body=body)) == [
            ("progress", {"completed": 0, "total": 0, "status": "pulling manifest"}),
            ("progress", {"completed": 40, "total": 100, "status": "pulling abc"}),
            ("progress", {"completed": 0, "total": 0, "status": "success"}),
            ("done", {}),
        ]

    def test_an_unknown_model(self, client: TestClient) -> None:
        body = iter([b'{"error": "file does not exist"}\n'])
        assert self.pull(client, Reply(body=body)) == [
            ("failed", {"error_code": "ai_model_missing"})
        ]

    @pytest.mark.parametrize("name", ["large:cloud", "team/large:120b-Cloud"])
    def test_a_cloud_model_is_refused(self, client: TestClient, name: str) -> None:
        response = client.post("/api/ai/ollama/pull", json={"model": name})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "cloud_model"

    def test_ollama_is_not_running(self, client: TestClient) -> None:
        use(client, "ollama", "http://127.0.0.1:9")
        text = client.post("/api/ai/ollama/pull", json={"model": "some:7b"}).text
        assert "ai_ollama_unreachable" in text

    @pytest.mark.parametrize("name", ["", "../x", "a b", "-x", "a" * 201])
    def test_strange_names_are_refused(self, client: TestClient, name: str) -> None:
        assert client.post("/api/ai/ollama/pull", json={"model": name}).status_code == 422


class TestModels:
    @pytest.fixture(autouse=True)
    def computer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(models, "_downloads", {})
        monkeypatch.setattr(system, "gpu", lambda: system.GPUInfo(accel="cuda", vram_mb=8_000))

    def test_list(self, client: TestClient) -> None:
        listed = {model["id"]: model for model in client.get("/api/models").json()}
        assert {"tiny", "base", "small", "medium", "large-v3", "large-v3-turbo"} < set(listed)
        assert listed["tiny"] == {
            "id": "tiny",
            "kind": "speech",
            "size_bytes": 78_203_619,
            "installed": False,
            "recommended": False,
            "download": None,
            "chip": None,
        }
        assert listed["large-v3"]["recommended"] is True
        assert listed["face_landmarker"]["kind"] == "face"

    def test_the_recommendation_follows_the_gpu_setting(self, client: TestClient) -> None:
        client.put("/api/settings", json={"whisper": {"use_gpu": False}})
        recommended = [
            model["id"]
            for model in client.get("/api/models").json()
            if model["recommended"] and model["kind"] == "speech"
        ]
        assert recommended[0] in ("base", "small")
        assert len(recommended) == 1

    def test_download_and_remove(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail(download: models.Download) -> None:
            download.received = download.spec.size_bytes // 2
            raise models.ModelDownloadError("no internet")

        monkeypatch.setattr(models, "_fetch_all", fail)
        assert client.post("/api/models/tiny/download").status_code == 202
        download = models.current_download("tiny")
        assert download is not None and download.finished.wait(5)
        listed = {model["id"]: model for model in client.get("/api/models").json()}
        assert listed["tiny"]["download"] == {
            "progress": 0.5,
            "error_code": "model_download_failed",
            "needed_bytes": None,
            "free_bytes": None,
        }
        assert client.delete("/api/models/tiny").status_code == 204
        listed = {model["id"]: model for model in client.get("/api/models").json()}
        assert listed["tiny"]["download"] is None

    def test_the_trial_of_a_mac(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(system, "gpu", lambda: system.GPUInfo(accel="mps"))
        apple_gpu._remember("tiny", apple_gpu.Answer("chip", 2.1))
        listed = {model["id"]: model["chip"] for model in client.get("/api/models").json()}
        assert listed["tiny"] == {"outcome": "chip", "gain": 2.1}
        assert listed["base"] is None
        assert listed["large-v3-turbo"] == {"outcome": "failed", "gain": None}
        assert listed["face_landmarker"] is None

    def test_a_model_in_use_stays(self, client: TestClient) -> None:
        store.create_source(Source(id="s", type="upload", path="x"))
        settings = {"whisper": {"model": "tiny"}}
        store.create_job(Job("j", "s", status="running", settings=settings))
        response = client.delete("/api/models/tiny")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "busy"
        assert client.delete("/api/models/base").status_code == 204

    def test_unknown_models(self, client: TestClient) -> None:
        assert client.post("/api/models/huge/download").status_code == 404
        assert client.delete("/api/models/huge").status_code == 404


def test_one_provider_is_checked_by_itself(client: TestClient, no_keyring: None) -> None:
    with serve(lambda _: Reply(body={"models": [{"name": "some:7b"}]})) as fake:
        use(client, "ollama", fake.url)
        found = client.get("/api/ai/providers/ollama").json()
        assert (found["name"], found["detail_code"]) == ("ollama", "ok")
        assert len(fake.requests) == 1
    assert client.get("/api/ai/providers/other").status_code == 404


def test_https_where_only_http_works_is_recognised(client: TestClient, no_keyring: None) -> None:
    with serve(lambda _: Reply(body={"models": [{"name": "some:7b"}]})) as fake:
        use(client, "ollama", fake.url.replace("http://", "https://"))
        assert client.get("/api/ai/providers/ollama").json()["detail_code"] == "http_only"
