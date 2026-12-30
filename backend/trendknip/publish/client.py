"""Client for the public API of Postiz, for the cloud and for own servers.

Interface: https://docs.postiz.com/public-api, checked against the source of
Postiz at commit ac644b1. The API key never appears in an error or a log line.
"""

from __future__ import annotations

import html
import os
import re
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Any, BinaryIO, Literal
from urllib.parse import quote

import httpx
from pydantic import AwareDatetime, BaseModel, TypeAdapter, ValidationError

from .errors import PublishError

#: Largest video Postiz accepts, on every installation.
MAX_UPLOAD_BYTES = 1024**3

#: Our own key in the settings of a post. Postiz stores settings it does not know
#: and returns them, which makes a post recognisable (SPECIFICATION.md, 9.5).
MARKER = "trendknip_id"

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
#: Postiz validates and stores a post before it answers.
_CREATE_TIMEOUT = httpx.Timeout(60.0, connect=10.0)
#: Postiz passes the file on to its storage before it answers.
_UPLOAD_TIMEOUT = httpx.Timeout(60.0, connect=10.0, read=600.0)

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


class PostizClient:
    def __init__(self, base_url: str, key: str) -> None:
        key = re.sub(r"^bearer\s+", "", key.strip(), flags=re.IGNORECASE)
        # httpx repeats an unusable header value in its error message.
        if not re.fullmatch(r"[\x21-\x7e]+", key):
            raise PublishError("key_invalid", "The key contains characters no key has.")
        self.base_url = base_url
        self._http = httpx.Client(
            # No redirects: the key must not travel to another server.
            headers={"Authorization": key},
            follow_redirects=False,
            timeout=_TIMEOUT,
        )

    def __enter__(self) -> PostizClient:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._http.close()

    def check(self) -> None:
        """Raise unless this address is the Postiz API and accepts the key."""
        answer = self._json(self._request("GET", "/is-connected"), code="bad_address")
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
        response = self._request("POST", "/posts", json=body, timeout=_CREATE_TIMEOUT)
        try:
            created = _CREATED.validate_json(response.content)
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

    def _request(self, method: str, path: str, **options: Any) -> httpx.Response:
        try:
            response = self._http.request(method, self.base_url + path, **options)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.UnsupportedProtocol) as exc:
            raise PublishError("unreachable", f"No connection ({type(exc).__name__}).") from None
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise PublishError(
                "unreachable", f"The connection was lost ({type(exc).__name__}).", uncertain=True
            ) from None
        if not response.is_success:
            error = _refusal(response)
            error.quote = _message(response) or None
            raise error
        return response

    @staticmethod
    def _json(response: httpx.Response, *, code: str = "postiz_error") -> Any:
        try:
            return response.json()
        except ValueError:
            raise PublishError(code, "The answer is not from the Postiz API.") from None


def _parse[T](adapter: TypeAdapter[T], value: Any) -> T:
    try:
        return adapter.validate_python(value)
    except ValidationError:
        raise PublishError("postiz_error", "Postiz sent an answer in an unknown form.") from None


def _refusal(response: httpx.Response) -> PublishError:
    status = response.status_code
    message = _message(response)
    if status == 429:
        wait = _seconds(response.headers.get("Retry-After")) or _LONGEST_WAIT_S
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


def _message(response: httpx.Response) -> str:
    """The explanation of Postiz. It uses ``msg`` in some places, ``message`` in others."""
    with suppress(ValueError):
        body = response.json()
        if isinstance(body, dict):
            value = body.get("msg") or body.get("message") or ""
            text = "; ".join(map(str, value)) if isinstance(value, list) else str(value)
            return text[:_LONGEST_ERROR]
    return ""


def _seconds(value: str | None) -> int | None:
    if value is None or not value.isdecimal():
        return None
    return min(int(value), _LONGEST_WAIT_S)
