"""Protection of the local server (SPECIFICATION.md, 13.1).

Any website open in the user's browser can try to reach a server on localhost.
Four independent checks stop that:

* the ``Host`` header must name this server, which defeats DNS rebinding;
* an ``Origin`` header, when present, must belong to the app;
* every call needs the session token that only the app shell knows;
* media URLs carry a short-lived signature instead, because a ``<video>``
  element cannot send headers.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections.abc import Iterable
from urllib.parse import parse_qs, quote, urlencode

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

TOKEN_HEADER = "X-TrendKnip-Token"  # noqa: S105 - a header name, not a secret

#: Origins of the Tauri webview. macOS and Linux use the custom scheme, Windows
#: uses the http form.
APP_ORIGINS = ("tauri://localhost", "http://tauri.localhost")

#: Paths that accept a signature instead of the token.
SIGNED_PREFIX = "/media/"

#: Long enough to scrub through a clip for an afternoon, short enough that a
#: leaked link is worthless tomorrow.
SIGNATURE_TTL_S = 6 * 60 * 60
#: The end is a whole number of these, so asking again gives the same link. With another
#: link every second the browser would fetch the same picture again and again.
SIGNATURE_BLOCK_S = 60 * 60


class Security:
    """The session token, the allowed origins, and URL signing for one process."""

    def __init__(self, token: str, origins: Iterable[str] = APP_ORIGINS) -> None:
        if len(token) < 16:
            raise ValueError("The session token must be at least 16 characters.")
        self._token = token.encode()
        self.origins = frozenset(origins)
        # A separate key: a signature must never reveal anything about the token.
        self._signing_key = secrets.token_bytes(32)

    def token_matches(self, candidate: str) -> bool:
        return hmac.compare_digest(candidate.encode(), self._token)

    def _signature(self, path: str, expires: int) -> str:
        message = f"{path}\n{expires}".encode()
        return hmac.new(self._signing_key, message, hashlib.sha256).hexdigest()

    def sign(self, path: str, *, ttl_s: int = SIGNATURE_TTL_S) -> str:
        """Return ``path`` with an expiry and signature appended.

        It works for at most ``ttl_s`` seconds, and up to one block less.
        """
        if not path.startswith(SIGNED_PREFIX):
            raise ValueError(f"Only paths below {SIGNED_PREFIX} can be signed.")
        expires = (int(time.time()) + ttl_s) // SIGNATURE_BLOCK_S * SIGNATURE_BLOCK_S
        query = urlencode({"exp": expires, "sig": self._signature(path, expires)})
        return f"{quote(path)}?{query}"

    def signature_matches(self, path: str, query: str) -> bool:
        params = parse_qs(query)
        try:
            expires = int(params["exp"][0])
            signature = params["sig"][0]
        except (KeyError, IndexError, ValueError):
            return False
        if expires < time.time():
            return False
        return hmac.compare_digest(signature.encode(), self._signature(path, expires).encode())


def _host_is_local(host: str) -> bool:
    name, _, port = host.partition(":")
    return name in ("127.0.0.1", "localhost") and (not port or port.isdigit())


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": {"code": code, "message": message}})


class SecurityMiddleware:
    """Reject anything that does not come from the app.

    Plain ASGI rather than ``BaseHTTPMiddleware``, which buffers and would break
    the event stream.
    """

    def __init__(self, app: ASGIApp, security: Security) -> None:
        self.app = app
        self.security = security

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            return  # no websockets: closing the connection is the whole answer

        rejection = self._check(scope)
        if rejection is not None:
            await rejection(scope, receive, send)
            return
        await self.app(scope, receive, send)

    def _check(self, scope: Scope) -> JSONResponse | None:
        headers = Headers(scope=scope)

        if not _host_is_local(headers.get("host", "")):
            return _error(403, "bad_host", "Unexpected Host header.")

        origin = headers.get("origin")
        if origin is not None and origin not in self.security.origins:
            return _error(403, "bad_origin", "This origin is not allowed.")

        path: str = scope["path"]
        if path.startswith(SIGNED_PREFIX):
            if self.security.signature_matches(path, scope["query_string"].decode("latin-1")):
                return None
            return _error(403, "bad_signature", "This link is invalid or has expired.")

        if not self.security.token_matches(headers.get(TOKEN_HEADER, "")):
            return _error(401, "bad_token", "The session token is missing or wrong.")
        return None
