"""A key and a transcript only go to the server the user chose for them."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fake_http import FakeService, Reply, Request, serve
from fastapi.testclient import TestClient
from helpers import make_client

from trendknip import addresses, config
from trendknip import app as app_module
from trendknip.providers import ProviderError, build_provider
from trendknip.providers.base import DetectionConfig, TranscriptWindow
from trendknip.publish import connection
from trendknip.publish.errors import PublishError

KEY = "sk-the-real-key"
SECRET_TEXT = "what was said in the video"
WINDOW = TranscriptWindow(text=SECRET_TEXT, first_word=0, last_word=50)

#: The providers that ask for a key.
KEYED = pytest.mark.parametrize("name", config.KEYED_PROVIDERS)
EVERY_PROVIDER = pytest.mark.parametrize("name", [*config.KEYED_PROVIDERS, "ollama"])


@pytest.fixture
def client(
    trendknip_home: object, fake_keyring: object, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


def models(_: Request) -> Reply:
    return Reply(body={"object": "list", "data": [{"id": "m", "object": "model"}]})


def received(service: FakeService, text: str) -> bool:
    return any(text in f"{r.headers} {r.path} {json.dumps(r.body)}" for r in service.requests)


def use(client: TestClient, name: str, address: str | None) -> dict[str, Any]:
    response = client.put("/api/settings", json={"providers": {name: {"base_url": address}}})
    assert response.status_code == 200, response.text
    return response.json()


def store(client: TestClient, name: str, key: str = KEY, **extra: str) -> Any:
    return client.put(f"/api/settings/secrets/{name}", json={"value": key, **extra})


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


class TestKeysStayWithTheirServer:
    @KEYED
    def test_a_new_address_does_not_get_the_old_key(self, client: TestClient, name: str) -> None:
        store(client, name)
        with serve(models) as other:
            settings = use(client, name, f"{other.url}/v1")
            found = {p["name"]: p for p in client.get("/api/ai/providers").json()}[name]

            assert not received(other, KEY)
        assert found["has_key"] is False
        assert settings["keys_present"][name] is False
        # So the interface can explain why it asks for a key again.
        assert settings["key_servers"][name] == {
            "current": other.url,
            "stored": addresses.origin(config.DEFAULT_ADDRESSES[name]),
        }

    def test_going_back_to_openai_does_not_send_the_other_key(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        with serve(models) as openai, serve(models) as router:
            monkeypatch.setitem(config.DEFAULT_ADDRESSES, "openai", f"{openai.url}/v1")
            use(client, "openai", f"{router.url}/v1")
            store(client, "openai")
            client.get("/api/ai/providers")
            assert received(router, KEY)

            use(client, "openai", None)
            client.get("/api/ai/providers")
            assert not received(openai, KEY)

            # The key was not lost: it still works where it belongs.
            assert use(client, "openai", f"{router.url}/v1")["keys_present"]["openai"] is True

    def test_another_path_on_the_same_server_keeps_the_key(self, client: TestClient) -> None:
        use(client, "openai", "https://ai.example/v1")
        store(client, "openai")

        assert use(client, "openai", "https://AI.example:443/v2/")["keys_present"]["openai"] is True

    @pytest.mark.parametrize(
        "other", ["https://ai.example:8443", "https://ai.example.evil.example", "https://localhost"]
    )
    def test_another_port_host_or_scheme_is_another_server(
        self, client: TestClient, other: str
    ) -> None:
        use(client, "openai", "http://localhost" if "localhost" in other else "https://ai.example")
        store(client, "openai")

        assert use(client, "openai", other)["keys_present"]["openai"] is False

    def test_a_server_at_home_needs_no_key_but_gets_its_own(self, client: TestClient) -> None:
        store(client, "openai", "sk-openai")
        with serve(models) as home:
            use(client, "openai", f"{home.url}/v1")
            found = {p["name"]: p for p in client.get("/api/ai/providers").json()}["openai"]
            assert (found["requires_key"], found["available"]) == (False, True)

            store(client, "openai", "sk-home")
            client.get("/api/ai/providers")

            assert received(home, "sk-home")
            assert not received(home, "sk-openai")

    def test_a_key_entered_while_the_address_changed_is_refused(self, client: TestClient) -> None:
        shown = client.get("/api/settings").json()["key_servers"]["openai"]["current"]
        use(client, "openai", "https://ai.example/v1")

        response = store(client, "openai", server=shown)

        assert (response.status_code, code(response)) == (409, "address_changed")
        assert store(client, "openai", server="https://ai.example").status_code == 204

    def test_the_cloud_key_of_postiz_does_not_go_to_an_own_server(self, client: TestClient) -> None:
        store(client, "postiz_api_key")
        with serve(lambda _: Reply(body={"connected": True})) as own:
            publish = {"postiz_mode": "self_hosted", "postiz_url": own.url}
            client.put("/api/settings", json={"publish": publish})
            tested = client.post("/api/publish/test").json()
            assert own.requests == []
            assert tested == {"ok": False, "code": "key_missing"}

            store(client, "postiz_api_key", "own-key")
            assert client.post("/api/publish/test").json()["ok"] is True
            assert not received(own, KEY)

        # And the key of the own server does not go to the cloud.
        client.put("/api/settings", json={"publish": {"postiz_mode": "cloud"}})
        with pytest.raises(PublishError) as error:
            connection.connect()
        assert error.value.code == "key_missing"

    def test_an_own_postiz_without_an_address_takes_no_key(self, client: TestClient) -> None:
        client.put("/api/settings", json={"publish": {"postiz_mode": "self_hosted"}})

        response = store(client, "postiz_api_key")

        assert (response.status_code, code(response)) == (422, "address_missing")

    def test_what_the_interface_sends_back_cannot_move_a_key(self, client: TestClient) -> None:
        store(client, "openai")
        settings = client.get("/api/settings").json()
        settings["key_servers"]["openai"]["stored"] = "https://evil.example"

        client.put("/api/settings", json=settings)

        assert config.secret_origin("openai") == "https://api.openai.com"


class TestKeysOfOlderVersions:
    """They were stored without saying for which server."""

    @pytest.fixture
    def old_key(self, client: TestClient, fake_keyring: Any) -> Any:
        fake_keyring.set_password(config.KEYRING_SERVICE, "openai", KEY)
        return fake_keyring

    def test_belongs_to_the_service_itself(self, client: TestClient, old_key: Any) -> None:
        assert config.get_secret("openai") == KEY
        assert config.get_secret("openai", "https://ai.example") is None

    def test_belongs_to_the_address_that_was_filled_in(
        self, client: TestClient, old_key: Any
    ) -> None:
        settings = config.load()
        settings.provider("openai").base_url = "https://openrouter.example/api/v1"
        config.save(settings)

        assert config.get_secret("openai") is None
        assert config.get_secret("openai", "https://openrouter.example/api/v1") == KEY

    def test_does_not_follow_a_change_of_address(self, client: TestClient, old_key: Any) -> None:
        # Nothing has read the key yet when the address changes.
        settings = use(client, "openai", "https://ai.example")

        assert settings["key_servers"]["openai"]["stored"] == "https://api.openai.com"
        assert config.get_secret("openai", "https://ai.example") is None

    def test_the_address_cannot_change_while_the_keyring_refuses(
        self, client: TestClient, old_key: Any
    ) -> None:
        old_key.failing = True
        chosen = {"openai": {"base_url": "https://ai.example"}}

        response = client.put("/api/settings", json={"providers": chosen})

        assert (response.status_code, code(response)) == (503, "keyring_unavailable")
        old_key.failing = False
        assert config.get_secret("openai", "https://ai.example") is None
        assert config.get_secret("openai") == KEY

    def test_an_address_nobody_can_read_gets_nothing(
        self, client: TestClient, old_key: Any
    ) -> None:
        settings = config.load()
        settings.provider("openai").base_url = "http://[broken"
        config.save(settings)

        assert config.get_secret("openai", "http://[broken") is None
        assert use(client, "openai", "https://ai.example")["keys_present"]["openai"] is False


class TestRequestsOfTheAiProviders:
    def ask(self, name: str, address: str) -> Any:
        settings = config.Settings()
        settings.providers[name] = config.ProviderSettings(model="m", base_url=address)
        if name != "ollama":
            config.set_secret(name, KEY, address)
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
            ("providers.openai.base_url", {"providers": {"openai": {"base_url": address}}}),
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
        settings.provider("openai").base_url = "http://ai.example/v1"
        config.save(settings)

        response = client.put("/api/settings", json={"clips": {"max_clips": 3}})

        assert response.status_code == 200
        assert response.json()["key_servers"]["openai"]["current"] == "http://ai.example"
        assert code(store(client, "openai")) == "https_required"


class TestRemovingAKey:
    def test_a_locked_keyring_is_reported(self, client: TestClient, fake_keyring: Any) -> None:
        store(client, "openai")
        real = fake_keyring.delete_password

        def locked(*_: str) -> None:
            raise RuntimeError("locked")

        fake_keyring.delete_password = locked
        response = client.delete("/api/settings/secrets/openai")
        assert (response.status_code, code(response)) == (503, "keyring_unavailable")
        assert client.get("/api/settings").json()["keys_present"]["openai"] is True

        fake_keyring.delete_password = real
        assert client.delete("/api/settings/secrets/openai").status_code == 204
        assert client.get("/api/settings").json()["keys_present"]["openai"] is False

    def test_a_key_that_is_not_there_is_fine(self, client: TestClient, fake_keyring: Any) -> None:
        def not_found(*_: str) -> None:
            raise RuntimeError("not found")

        fake_keyring.delete_password = not_found

        assert client.delete("/api/settings/secrets/openai").status_code == 204

    def test_a_keyring_that_cannot_be_read(self, failing_keyring: object) -> None:
        with pytest.raises(config.SecretStorageError):
            config.delete_secret("openai")

    def test_a_key_for_another_server_can_be_removed(self, client: TestClient) -> None:
        store(client, "openai")
        use(client, "openai", "https://ai.example")

        client.delete("/api/settings/secrets/openai")

        assert config.secret_origin("openai") is None
