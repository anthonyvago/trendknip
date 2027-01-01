"""A key and a transcript only go to the server the user chose for them."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fake_http import FakeService, Reply, Request, serve
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import app as app_module
from trendknip import config
from trendknip.providers import ProviderError, build_provider
from trendknip.providers.base import DetectionConfig, TranscriptWindow

KEY = "sk-the-real-key"
SECRET_TEXT = "what was said in the video"
WINDOW = TranscriptWindow(text=SECRET_TEXT, first_word=0, last_word=50)

#: The only key for a server that the user chooses.
POSTIZ = "postiz_api_key"
EVERY_PROVIDER = pytest.mark.parametrize("name", config.AI_PROVIDERS)


@pytest.fixture
def client(
    trendknip_home: object, fake_keyring: object, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def models(_: Request) -> Reply:
    return Reply(body={"models": [{"name": "m"}]})


def received(service: FakeService, text: str) -> bool:
    return any(text in f"{r.headers} {r.path} {json.dumps(r.body)}" for r in service.requests)


def use(client: TestClient, address: str) -> dict[str, Any]:
    response = client.put("/api/settings", json={"publish": {"postiz_url": address}})
    assert response.status_code == 200, response.text
    return response.json()


def store(client: TestClient, name: str, key: str = KEY, **extra: str) -> Any:
    return client.put(f"/api/settings/secrets/{name}", json={"value": key, **extra})


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


class TestKeysStayWithTheirServer:
    def test_going_back_finds_the_key_again(self, client: TestClient) -> None:
        use(client, "https://first.example")
        store(client, POSTIZ)
        settings = use(client, "https://second.example")
        assert settings["keys_present"][POSTIZ] is False
        # So the interface can explain why it asks for a key again.
        assert settings["key_servers"][POSTIZ] == {
            "current": "https://second.example",
            "stored": "https://first.example",
        }
        assert use(client, "https://first.example")["keys_present"][POSTIZ] is True

    def test_another_path_on_the_same_server_keeps_the_key(self, client: TestClient) -> None:
        use(client, "https://ai.example/v1")
        store(client, POSTIZ)

        assert use(client, "https://AI.example:443/v2/")["keys_present"][POSTIZ] is True

    @pytest.mark.parametrize(
        "other", ["https://ai.example:8443", "https://ai.example.evil.example", "https://localhost"]
    )
    def test_another_port_host_or_scheme_is_another_server(
        self, client: TestClient, other: str
    ) -> None:
        use(client, "http://localhost" if "localhost" in other else "https://ai.example")
        store(client, POSTIZ)

        assert use(client, other)["keys_present"][POSTIZ] is False

    def test_a_key_entered_while_the_address_changed_is_refused(self, client: TestClient) -> None:
        use(client, "https://first.example")
        shown = client.get("/api/settings").json()["key_servers"][POSTIZ]["current"]
        use(client, "https://ai.example/v1")

        response = store(client, POSTIZ, server=shown)

        assert (response.status_code, code(response)) == (409, "address_changed")
        assert store(client, POSTIZ, server="https://ai.example").status_code == 204

    def test_the_key_of_one_postiz_does_not_go_to_another(self, client: TestClient) -> None:
        client.put("/api/settings", json={"publish": {"postiz_url": "https://postiz.example"}})
        store(client, "postiz_api_key")
        with serve(lambda _: Reply(body={"connected": True})) as own:
            client.put("/api/settings", json={"publish": {"postiz_url": own.url}})
            tested = client.post("/api/publish/test").json()
            assert own.requests == []
            assert tested == {"ok": False, "code": "key_missing"}

            store(client, "postiz_api_key", "own-key")
            assert client.post("/api/publish/test").json()["ok"] is True
            assert not received(own, KEY)

    def test_postiz_without_an_address_takes_no_key(self, client: TestClient) -> None:
        response = store(client, "postiz_api_key")

        assert (response.status_code, code(response)) == (422, "address_missing")

    def test_what_the_interface_sends_back_cannot_move_a_key(self, client: TestClient) -> None:
        use(client, "https://first.example")
        store(client, POSTIZ)
        settings = client.get("/api/settings").json()
        settings["key_servers"][POSTIZ]["stored"] = "https://evil.example"

        client.put("/api/settings", json=settings)

        assert config.secret_origin(POSTIZ) == "https://first.example"


class TestKeysOfOlderVersions:
    """They were stored without saying for which server."""

    @pytest.fixture
    def old_key(self, client: TestClient, fake_keyring: Any) -> Any:
        settings = config.load()
        settings.publish.postiz_url = "https://first.example/api"
        config.save(settings)
        fake_keyring.set_password(config.KEYRING_SERVICE, POSTIZ, KEY)
        return fake_keyring

    def test_belongs_to_the_service_itself(self, client: TestClient, fake_keyring: Any) -> None:
        fake_keyring.set_password(config.KEYRING_SERVICE, "youtube_api_key", KEY)
        assert config.get_secret("youtube_api_key") == KEY
        assert config.get_secret("youtube_api_key", "https://ai.example") is None

    def test_belongs_to_the_address_that_was_filled_in(self, old_key: Any) -> None:
        assert config.get_secret(POSTIZ, "https://second.example") is None
        assert config.get_secret(POSTIZ, "https://first.example") == KEY

    def test_does_not_follow_a_change_of_address(self, client: TestClient, old_key: Any) -> None:
        # Nothing has read the key yet when the address changes.
        settings = use(client, "https://second.example")

        assert settings["key_servers"][POSTIZ]["stored"] == "https://first.example"
        assert config.get_secret(POSTIZ, "https://second.example") is None

    def test_the_address_cannot_change_while_the_keyring_refuses(
        self, client: TestClient, old_key: Any
    ) -> None:
        old_key.failing = True

        response = client.put(
            "/api/settings", json={"publish": {"postiz_url": "https://second.example"}}
        )

        assert (response.status_code, code(response)) == (503, "keyring_unavailable")
        old_key.failing = False
        assert config.get_secret(POSTIZ, "https://second.example") is None
        assert config.get_secret(POSTIZ, "https://first.example") == KEY

    def test_an_address_nobody_can_read_gets_nothing(
        self, client: TestClient, old_key: Any
    ) -> None:
        settings = config.load()
        settings.publish.postiz_url = "http://[broken"
        config.save(settings)

        assert config.get_secret(POSTIZ, "http://[broken") is None
        assert use(client, "https://second.example")["keys_present"][POSTIZ] is False


class TestRequestsOfTheAiProviders:
    def ask(self, name: str, address: str) -> Any:
        settings = config.Settings()
        settings.providers[name] = config.ProviderSettings(model="m", base_url=address)
        return build_provider(name, settings)

    @EVERY_PROVIDER
    async def test_a_redirect_is_not_followed(self, fake_keyring: object, name: str) -> None:
        with serve(models) as elsewhere:
            target = elsewhere.url.replace("127.0.0.1", "localhost")
            redirect = Reply(307, b"", {"Location": f"{target}/x"})
            with serve(lambda _: redirect) as first:
                provider = self.ask(name, first.url)
                for call in (
                    provider.list_models(),
                    provider.detect_highlights(WINDOW, DetectionConfig()),
                ):
                    with pytest.raises(ProviderError) as error:
                        await call
                    assert error.value.code == provider.unreachable_code
                assert received(first, SECRET_TEXT)
            assert elsewhere.requests == []

    @EVERY_PROVIDER
    async def test_no_proxy_on_the_way_to_the_own_network(
        self, fake_keyring: object, name: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for variable in ("NO_PROXY", "no_proxy"):
            monkeypatch.delenv(variable, raising=False)
        with serve(models) as proxy, serve(models) as home:
            for variable in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
                monkeypatch.setenv(variable, proxy.url)
            with pytest.raises(ProviderError):
                await self.ask(name, home.url).detect_highlights(WINDOW, DetectionConfig())

            assert received(home, SECRET_TEXT)
            # Another address at home. Nothing answers there, and the proxy hears nothing.
            with pytest.raises(ProviderError):
                await self.ask(name, "http://127.0.0.2:9").list_models()
            assert proxy.requests == []

    @EVERY_PROVIDER
    async def test_the_internet_needs_https(self, fake_keyring: object, name: str) -> None:
        provider = self.ask(name, "http://ai.example/v1")

        with pytest.raises(ProviderError, match="unencrypted") as error:
            await provider.detect_highlights(WINDOW, DetectionConfig())
        assert error.value.code == provider.unreachable_code
        with pytest.raises(ProviderError, match="unencrypted"):
            await provider.list_models()

    async def test_downloading_a_model_is_checked_too(self) -> None:
        with pytest.raises(ProviderError, match="unencrypted"):
            async for _ in self.ask("ollama", "http://ai.example").pull("m"):
                pass


class TestAddressesInTheSettings:
    @pytest.mark.parametrize(
        ("address", "expected"),
        [
            ("https://me:secret@ai.example/v1", "bad_address"),
            ("https://me@ai.example", "bad_address"),
            ("https://@ai.example", "bad_address"),
            ("https://ai.example\\@localhost", "bad_address"),
            ("ftp://ai.example", "bad_address"),
            ("http://127.1", "bad_address"),
            ("http://ai.example/v1", "https_required"),
        ],
    )
    def test_unsafe_ones_are_refused(self, client: TestClient, address: str, expected: str) -> None:
        places: list[tuple[str, dict[str, Any]]] = [
            ("providers.ollama.base_url", {"providers": {"ollama": {"base_url": address}}}),
            ("publish.postiz_url", {"publish": {"postiz_url": address}}),
        ]
        for field, change in places:
            response = client.put("/api/settings", json=change)

            assert (response.status_code, code(response)) == (422, expected)
            assert response.json()["detail"]["fields"] == [field]
            assert "secret" not in response.text
        assert "ai.example" not in client.get("/api/settings").text

    def test_an_old_unsafe_address_does_not_block_other_settings(self, client: TestClient) -> None:
        settings = config.load()
        settings.publish.postiz_url = "http://ai.example/v1"
        config.save(settings)

        response = client.put("/api/settings", json={"clips": {"max_clips": 3}})

        assert response.status_code == 200
        assert response.json()["key_servers"][POSTIZ]["current"] == "http://ai.example"
        assert code(store(client, POSTIZ)) == "https_required"


class TestRemovingAKey:
    def test_a_locked_keyring_is_reported(self, client: TestClient, fake_keyring: Any) -> None:
        store(client, "pexels_api_key")
        real = fake_keyring.delete_password

        def locked(*_: str) -> None:
            raise RuntimeError("locked")

        fake_keyring.delete_password = locked
        response = client.delete("/api/settings/secrets/pexels_api_key")
        assert (response.status_code, code(response)) == (503, "keyring_unavailable")
        assert client.get("/api/settings").json()["keys_present"]["pexels_api_key"] is True

        fake_keyring.delete_password = real
        assert client.delete("/api/settings/secrets/pexels_api_key").status_code == 204
        assert client.get("/api/settings").json()["keys_present"]["pexels_api_key"] is False

    def test_a_key_that_is_not_there_is_fine(self, client: TestClient, fake_keyring: Any) -> None:
        def not_found(*_: str) -> None:
            raise RuntimeError("not found")

        fake_keyring.delete_password = not_found

        assert client.delete("/api/settings/secrets/pexels_api_key").status_code == 204

    def test_a_keyring_that_cannot_be_read(self, failing_keyring: object) -> None:
        with pytest.raises(config.SecretStorageError):
            config.delete_secret("pexels_api_key")

    def test_a_key_for_another_server_can_be_removed(self, client: TestClient) -> None:
        use(client, "https://first.example")
        store(client, POSTIZ)
        use(client, "https://ai.example")

        client.delete(f"/api/settings/secrets/{POSTIZ}")

        assert config.secret_origin(POSTIZ) is None
