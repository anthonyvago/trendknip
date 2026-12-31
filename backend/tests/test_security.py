"""The local server must only answer the app itself (SPECIFICATION.md, 13.1)."""

from __future__ import annotations

from collections.abc import Iterator
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient
from helpers import TOKEN, make_client

from trendknip import app as app_module
from trendknip.app import create_app
from trendknip.security import SIGNATURE_BLOCK_S, SIGNATURE_TTL_S, TOKEN_HEADER, Security


@pytest.fixture
def anonymous(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client(authenticated=False) as client:
        yield client


def _routes() -> list[tuple[str, str]]:
    paths = create_app(Security(TOKEN)).openapi()["paths"]
    return [
        (method.upper(), path)
        for path, operations in paths.items()
        for method in operations
        if not path.startswith("/media/")
    ]


def test_there_are_routes_to_check() -> None:
    assert len(_routes()) > 15


@pytest.mark.parametrize(("method", "path"), _routes())
def test_every_route_needs_the_token(anonymous: TestClient, method: str, path: str) -> None:
    assert anonymous.request(method, path).status_code == 401


def test_health_needs_the_token(anonymous: TestClient) -> None:
    assert anonymous.get("/api/health").status_code == 401
    assert anonymous.get("/api/health", headers={TOKEN_HEADER: TOKEN}).status_code == 200


def test_a_wrong_token_is_refused(anonymous: TestClient) -> None:
    response = anonymous.get("/api/health", headers={TOKEN_HEADER: TOKEN + "x"})
    assert response.json()["detail"]["code"] == "bad_token"


def test_schema_and_docs_are_not_served(anonymous: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert anonymous.get(path, headers={TOKEN_HEADER: TOKEN}).status_code == 404


class TestOrigin:
    def test_a_website_is_refused_even_with_the_token(self, anonymous: TestClient) -> None:
        response = anonymous.get(
            "/api/health", headers={TOKEN_HEADER: TOKEN, "Origin": "https://evil.example"}
        )
        assert response.status_code == 403
        assert "access-control-allow-origin" not in response.headers

    def test_the_app_gets_cors_headers(self, anonymous: TestClient) -> None:
        origin = "tauri://localhost"
        response = anonymous.get("/api/health", headers={TOKEN_HEADER: TOKEN, "Origin": origin})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin

    def test_the_app_can_send_a_preflight(self, anonymous: TestClient) -> None:
        response = anonymous.options(
            "/api/settings",
            headers={
                "Origin": "http://tauri.localhost",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": TOKEN_HEADER,
            },
        )
        assert response.status_code == 200

    def test_a_website_preflight_fails(self, anonymous: TestClient) -> None:
        response = anonymous.options(
            "/api/settings",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "PUT"},
        )
        assert response.status_code == 400


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "127.0.0.1.evil.example"])
def test_dns_rebinding_is_refused(anonymous: TestClient, host: str) -> None:
    response = anonymous.get("/api/health", headers={TOKEN_HEADER: TOKEN, "Host": host})
    assert response.json()["detail"]["code"] == "bad_host"


class TestSignedLinks:
    def _split(self, url: str) -> tuple[str, str]:
        path, _, query = url.partition("?")
        return path, query

    def test_a_signed_link_is_accepted(self) -> None:
        security = Security(TOKEN)
        assert security.signature_matches(*self._split(security.sign("/media/source/abc")))

    def test_a_signature_is_bound_to_its_path(self) -> None:
        security = Security(TOKEN)
        _, query = self._split(security.sign("/media/source/abc"))
        assert not security.signature_matches("/media/source/xyz", query)

    def test_an_expired_link_is_refused(self) -> None:
        security = Security(TOKEN)
        assert not security.signature_matches(
            *self._split(security.sign("/media/source/abc", ttl_s=-1))
        )

    def test_a_link_stays_the_same_for_a_while(self, monkeypatch: pytest.MonkeyPatch) -> None:
        security = Security(TOKEN)
        links = set()
        for now in range(1_800_000_000, 1_800_000_000 + 2 * SIGNATURE_BLOCK_S, 60):
            monkeypatch.setattr("time.time", lambda now=now: now + 0.4)
            link = security.sign("/media/thumbnail/abc")
            links.add(link)
            assert security.signature_matches(*self._split(link))
            lives = int(parse_qs(link.partition("?")[2])["exp"][0]) - now
            assert SIGNATURE_TTL_S - SIGNATURE_BLOCK_S < lives <= SIGNATURE_TTL_S
        assert len(links) == 3

    @pytest.mark.parametrize("query", ["", "exp=1", "sig=x", "exp=x&sig=y", "exp=9999999999&sig=é"])
    def test_malformed_queries_are_refused(self, query: str) -> None:
        assert not Security(TOKEN).signature_matches("/media/source/abc", query)

    def test_links_from_another_session_are_refused(self) -> None:
        link = Security(TOKEN).sign("/media/source/abc")
        assert not Security(TOKEN).signature_matches(*self._split(link))

    def test_the_token_does_not_open_media(self, anonymous: TestClient) -> None:
        response = anonymous.get("/media/source/abc", headers={TOKEN_HEADER: TOKEN})
        assert response.json()["detail"]["code"] == "bad_signature"


def test_short_tokens_are_refused() -> None:
    with pytest.raises(ValueError):
        Security("short")
