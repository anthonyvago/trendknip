"""Client for the public API of Postiz, for the cloud and for own servers.

Interface: https://docs.postiz.com/public-api, checked against the source of
Postiz at commit ac644b1. The API key never appears in an error or a log line.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import os
import re
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO, Literal
from urllib.parse import quote, urlsplit

import httpx
from pydantic import AwareDatetime, BaseModel, TypeAdapter, ValidationError

from .address import is_private_host
from .errors import PublishError

#: Largest video Postiz accepts, on every installation.
MAX_UPLOAD_BYTES = 1024**3

#: Our own key in the settings of a post. Postiz stores settings it does not know
#: and returns them, which makes a post recognisable (SPECIFICATION.md, 9.5).
MARKER = "trendknip_id"

#: Longest silence during a call.
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
#: Postiz passes an upload on to its storage before it answers.
_UPLOAD_TIMEOUT = httpx.Timeout(60.0, connect=10.0, read=600.0)

#: Longest time for a whole call. A server that sends one byte per second never
#: exceeds the timeouts above.
_DEADLINE_S = 30.0
_CREATE_DEADLINE_S = 60.0
_CHECK_DEADLINE_S = 10.0
_UPLOAD_DEADLINE_S = 600.0
#: Upload speed below which waiting makes no sense.
_SLOWEST_BYTES_PER_S = 50_000

#: Room for thousands of posts. Anything larger is not an answer of Postiz.
_LARGEST_ANSWER = 16 * 1024**2

_LONGEST_WAIT_S = 3600
_LONGEST_ERROR = 500


class RemoteChannel(BaseModel):
    id: str
    name: str = ""
    identifier: str
    picture: str | None = None
    disabled: bool = False
    refreshNeeded: bool = False  # noqa: N815 - name in the API


class Media(BaseModel):
    id: str
    path: str


class _Attachment(BaseModel):
    id: str | None = None


class _PostIntegration(BaseModel):
    id: str


class RemotePost(BaseModel):
    id: str
    content: str = ""
    publishDate: AwareDatetime  # noqa: N815
    releaseURL: str | None = None  # noqa: N815
    state: Literal["QUEUE", "PUBLISHED", "ERROR", "DRAFT"]
    error: str | None = None
    integration: _PostIntegration
    #: The documentation says object, the server sends text with JSON.
    settings: Any = None
    #: None on servers that do not know ``includeAttachments`` yet.
    attachments: list[_Attachment] | None = None


class _PostPage(BaseModel):
    posts: list[RemotePost]
    hasMore: bool = False  # noqa: N815


class _CreatedPost(BaseModel):
    postId: str  # noqa: N815


_CHANNELS = TypeAdapter(list[RemoteChannel])
_CREATED = TypeAdapter(list[_CreatedPost])


def to_html(text: str) -> str:
    """The text as Postiz expects it: one paragraph per line.

    Postiz treats content as HTML. Plain text would lose everything that looks
    like a tag, and a ``&`` would be posted as ``&amp;``.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "".join(f"<p>{html.escape(line, quote=False)}</p>" for line in lines)


class _CountingFile:
    """Reports how much of the file was read, so the upload can show progress."""

    def __init__(self, file: BinaryIO, size: int, progress: Callable[[float], None]) -> None:
        self._file = file
        self._size = size
        self._progress = progress

    def fileno(self) -> int:
        return self._file.fileno()

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        return self._file.seek(offset, whence)

    def tell(self) -> int:
        return self._file.tell()

    def read(self, size: int = -1) -> bytes:
        chunk = self._file.read(size)
        if self._size:
            self._progress(self._file.tell() / self._size)
        return chunk


@dataclass(frozen=True)
class _Answer:
    status: int
    headers: httpx.Headers
    body: bytes


class PostizClient:
    def __init__(self, base_url: str, key: str) -> None:
        key = re.sub(r"^bearer\s+", "", key.strip(), flags=re.IGNORECASE)
        # httpx repeats an unusable header value in its error message.
        if not re.fullmatch(r"[\x21-\x7e]+", key):
            raise PublishError("key_invalid", "The key contains characters no key has.")
        self.base_url = base_url
        #: Identifies the account without revealing the key.
        self.account = hashlib.sha256(f"{base_url} {key}".encode()).hexdigest()
        self._key = key

    def check(self) -> None:
        """Raise unless this address is the Postiz API and accepts the key."""
        answer = self._json(
            self._request("GET", "/is-connected", deadline=_CHECK_DEADLINE_S), code="bad_address"
        )
        if not isinstance(answer, dict) or answer.get("connected") is not True:
            raise PublishError("bad_address", "The server is not a Postiz API.")

    def channels(self) -> list[RemoteChannel]:
        return _parse(_CHANNELS, self._json(self._request("GET", "/integrations")))

    def posts(self, start: datetime, end: datetime) -> list[RemotePost]:
        """Every post with a date in the range, in any state. Deleted ones are absent."""
        params = {
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "includeAttachments": "true",
        }
        answer = self._json(self._request("GET", "/posts", params=params))
        page = _parse(TypeAdapter(_PostPage), answer)
        if page.hasMore:
            # A missing post would look like a post that does not exist.
            raise PublishError("postiz_error", "Postiz returned an incomplete list of posts.")
        return page.posts

    def upload(self, file: Path, progress: Callable[[float], None]) -> Media:
        """Send the file in pieces; it never sits in memory as a whole."""
        size = file.stat().st_size
        if size > MAX_UPLOAD_BYTES:
            raise PublishError("file_too_large", "Postiz accepts videos up to 1 GB.")
        with file.open("rb") as handle:
            counting = _CountingFile(handle, size, progress)
            response = self._request(
                "POST",
                "/upload",
                files={"file": ("clip.mp4", counting, "video/mp4")},
                timeout=_UPLOAD_TIMEOUT,
                deadline=_UPLOAD_DEADLINE_S + size / _SLOWEST_BYTES_PER_S,
            )
        return _parse(TypeAdapter(Media), self._json(response))

    def create_post(
        self,
        *,
        mode: str,
        date: datetime,
        integration_id: str,
        content: str,
        media: Media,
        settings: dict[str, Any],
    ) -> tuple[str, int | None]:
        """Create one post. Returns its ID and the seconds to wait before the next.

        An error with ``uncertain`` set means the post may exist.
        """
        body = {
            "type": mode,
            "date": date.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "shortLink": False,
            "tags": [],
            "posts": [
                {
                    "integration": {"id": integration_id},
                    "value": [{"content": to_html(content), "image": [media.model_dump()]}],
                    "settings": settings,
                }
            ],
        }
        response = self._request("POST", "/posts", json=body, deadline=_CREATE_DEADLINE_S)
        try:
            created = _CREATED.validate_json(response.body)
            post_id = created[0].postId
        except (ValidationError, IndexError) as exc:
            raise PublishError(
                "unknown_outcome", "Postiz did not confirm the post.", uncertain=True
            ) from exc

        wait = None
        if response.headers.get("X-RateLimit-Remaining") == "0":
            wait = _seconds(response.headers.get("X-RateLimit-Reset"))
        return post_id, wait

    def delete_post(self, post_id: str) -> None:
        """Delete a post. One that is already gone is fine."""
        self._request("DELETE", f"/posts/{quote(post_id, safe='')}")

    # -- plumbing ----------------------------------------------------------

    def _request(
        self, method: str, path: str, *, deadline: float | None = None, **options: Any
    ) -> _Answer:
        try:
            answer = asyncio.run(self._send(method, path, deadline or _DEADLINE_S, options))
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.UnsupportedProtocol) as exc:
            raise PublishError("unreachable", f"No connection ({type(exc).__name__}).") from None
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError) as exc:
            raise PublishError(
                "unreachable", f"The connection was lost ({type(exc).__name__}).", uncertain=True
            ) from None
        if not 200 <= answer.status < 300:
            error = _refusal(answer)
            error.quote = _message(answer) or None
            raise error
        return answer

    async def _send(
        self, method: str, path: str, deadline: float, options: dict[str, Any]
    ) -> _Answer:
        # Its own event loop, because only there a call can be stopped at any point.
        # With a transport of our own, httpx ignores the proxy settings of the
        # computer: a proxy would see the key on its way to a private address.
        private = is_private_host(urlsplit(self.base_url).hostname or "")
        async with (
            asyncio.timeout(deadline),
            httpx.AsyncClient(
                headers={"Authorization": self._key},
                # No redirects: the key must not travel to another server.
                follow_redirects=False,
                timeout=options.pop("timeout", _TIMEOUT),
                transport=httpx.AsyncHTTPTransport() if private else None,
            ) as http,
            http.stream(method, self.base_url + path, **options) as response,
        ):
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > _LARGEST_ANSWER:
                    raise PublishError(
                        "postiz_error", "The answer of the server is too large.", uncertain=True
                    )
            return _Answer(response.status_code, response.headers, bytes(body))

    @staticmethod
    def _json(answer: _Answer, *, code: str = "postiz_error") -> Any:
        try:
            return json.loads(answer.body)
        except (ValueError, RecursionError):
            raise PublishError(code, "The answer is not from the Postiz API.") from None


def _parse[T](adapter: TypeAdapter[T], value: Any) -> T:
    try:
        return adapter.validate_python(value)
    except ValidationError:
        raise PublishError("postiz_error", "Postiz sent an answer in an unknown form.") from None


def _refusal(answer: _Answer) -> PublishError:
    status = answer.status
    message = _message(answer)
    if status == 429:
        wait = _seconds(answer.headers.get("Retry-After")) or _LONGEST_WAIT_S
        return PublishError("rate_limited", "The hourly limit is reached.", retry_after_s=wait)
    if status in (401, 403):
        # Postiz always explains a refused key; anything else is another server.
        if not message:
            return PublishError("bad_address", "The server is not a Postiz API.")
        if "subscription" in message.lower():
            return PublishError("no_subscription", message)
        return PublishError("key_invalid", message)
    if status == 402:
        return PublishError("plan_limit", message or "The plan does not allow more posts.")
    if status == 413 or "too large" in message.lower():
        return PublishError("file_too_large", message or "The server refuses files this large.")
    if status == 400:
        return PublishError("postiz_refused", message or "Postiz refused the post.")
    if status < 500:
        return PublishError("bad_address", f"Unexpected answer {status}.")
    return PublishError("postiz_error", f"Postiz failed with status {status}.", uncertain=True)


def _message(answer: _Answer) -> str:
    """The explanation of Postiz. It uses ``msg`` in some places, ``message`` in others."""
    with suppress(ValueError, RecursionError):
        body = json.loads(answer.body)
        if isinstance(body, dict):
            value = body.get("msg") or body.get("message") or ""
            text = "; ".join(map(str, value)) if isinstance(value, list) else str(value)
            return text[:_LONGEST_ERROR]
    return ""


def _seconds(value: str | None) -> int | None:
    if value is None or not re.fullmatch(r"[0-9]{1,9}", value):
        return None
    return min(int(value), _LONGEST_WAIT_S)
