"""A small Postiz for tests, on a real local port.

Written from the public documentation and from what the real server was seen to do
(SPECIFICATION.md, chapter 9). It can break the connection at any point, which is
how the tests prove that a post is never made twice.
"""

from __future__ import annotations

import html
import json
import re
import socket
import struct
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Literal
from urllib.parse import parse_qs, unquote, urlsplit

KEY = "test-key-0123456789"

#: "received": the request is in, nothing happened yet. "handled": it was carried
#: out, but the answer was not sent.
Phase = Literal["received", "handled"]

CHANNELS: list[dict[str, Any]] = [
    {"id": "ch-youtube", "name": "Mijn kanaal", "identifier": "youtube"},
    {"id": "ch-instagram", "name": "mijn.insta", "identifier": "instagram"},
    {"id": "ch-tiktok", "name": "mijntiktok", "identifier": "tiktok"},
    {"id": "ch-linkedin", "name": "Mijn bedrijf", "identifier": "linkedin-page"},
    {"id": "ch-expired", "name": "Oude pagina", "identifier": "facebook", "refreshNeeded": True},
    {"id": "ch-threads", "name": "mijnthreads", "identifier": "threads"},
]

_REQUIRED_SETTINGS = {
    "youtube": ("title", "type"),
    "instagram": ("post_type",),
    "instagram-standalone": ("post_type",),
    "tiktok": (
        "privacy_level",
        "duet",
        "stitch",
        "comment",
        "autoAddMusic",
        "brand_content_toggle",
        "brand_organic_toggle",
        "content_posting_method",
    ),
}


class Refused(Exception):
    def __init__(self, status: int, body: dict[str, Any], headers: dict[str, str] | None = None):
        self.status = status
        self.body = body
        self.headers = headers or {}


class FakePostiz:
    def __init__(self, *, prefix: str = "/api/public/v1") -> None:
        self.prefix = prefix
        self.key = KEY
        self.channels = [
            {"picture": None, "disabled": False, "refreshNeeded": False, **channel}
            for channel in CHANNELS
        ]
        self.posts: list[dict[str, Any]] = []
        self.media: dict[str, int] = {}
        self.calls: list[str] = []
        #: Posts allowed per hour. None is unlimited.
        self.limit: int | None = None
        #: Servers from before `settings` and `attachments` were in the list.
        self.old_version = False
        self._traps: dict[tuple[str, Phase], list[Callable[[], None] | Refused | None]] = {}
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._server.daemon_threads = True

    @property
    def address(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}"

    @property
    def url(self) -> str:
        return self.address + self.prefix

    def start(self) -> FakePostiz:
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def __enter__(self) -> FakePostiz:
        return self.start()

    def __exit__(self, *_: object) -> None:
        self.stop()

    def cut(self, call: str, phase: Phase) -> None:
        """Break the connection once, during a call such as ``POST /posts``."""
        self._traps.setdefault((call, phase), []).append(None)

    def answer(self, call: str, status: int, body: dict[str, Any], *, phase: Phase) -> None:
        """Give this answer once."""
        self._traps.setdefault((call, phase), []).append(Refused(status, body))

    def do(self, call: str, phase: Phase, action: Callable[[], None]) -> None:
        """Run something once at this point, then break the connection."""
        self._traps.setdefault((call, phase), []).append(action)

    def count(self, call: str) -> int:
        return self.calls.count(call)

    def text_of(self, post: dict[str, Any]) -> str:
        """What the platform gets to see of the HTML that Postiz stores."""
        content = post["content"]
        if "<p>" not in content:
            return content
        body = re.sub(r"<p>", "\n", content.removeprefix("<p>")).replace("</p>", "")
        return html.unescape(re.sub(r"<[^>]*>", "", body))

    # -- the API -----------------------------------------------------------

    def handle(self, call: str, path: str, query: dict[str, str], body: Any) -> Any:
        if call == "GET /is-connected":
            return {"connected": True}
        if call == "GET /integrations":
            return self.channels
        if call == "POST /upload":
            return self._upload(body)
        if call == "POST /posts":
            return self._create(json.loads(body))
        if call == "GET /posts":
            return self._list(query)
        if call == "DELETE /posts":
            return self._delete(unquote(path.rsplit("/", 1)[-1]))
        raise Refused(404, {"statusCode": 404, "message": f"Cannot {call}"})

    def _upload(self, body: bytes) -> dict[str, Any]:
        head, _, rest = body.partition(b"\r\n\r\n")
        if b'name="file"' not in head or b"ftyp" not in rest[:16]:
            raise Refused(400, {"message": "Unsupported file type.", "statusCode": 400})
        media_id = uuid.uuid4().hex
        self.media[media_id] = len(rest)
        name = f"{media_id}.mp4"
        return {"id": media_id, "name": name, "path": f"{self.address}/uploads/{name}"}

    def _create(self, body: dict[str, Any]) -> list[dict[str, str]]:
        created = []
        for item in body["posts"]:
            channel = next((c for c in self.channels if c["id"] == item["integration"]["id"]), None)
            if channel is None:
                raise Refused(400, {"message": "Integration not found", "statusCode": 400})
            settings = item["settings"]
            for name in _REQUIRED_SETTINGS.get(channel["identifier"], ()):
                if name not in settings:
                    raise Refused(400, {"message": [f"{name} is required"], "statusCode": 400})
            value = item["value"][0]
            if any(image["id"] not in self.media for image in value["image"]):
                raise Refused(400, {"message": "Unknown media", "statusCode": 400})
            now = datetime.now(UTC).replace(second=0, microsecond=0)
            created.append(
                {
                    "id": uuid.uuid4().hex,
                    "content": value["content"],
                    "publishDate": now.isoformat() if body["type"] == "now" else body["date"],
                    "releaseURL": None,
                    "state": "DRAFT" if body["type"] == "draft" else "QUEUE",
                    "error": None,
                    "settings": json.dumps(settings),
                    "attachments": value["image"],
                    "integration": {
                        "id": channel["id"],
                        "providerIdentifier": channel["identifier"],
                        "name": channel["name"],
                    },
                }
            )
        self.posts += created
        return [{"postId": p["id"], "integration": p["integration"]["id"]} for p in created]

    def _list(self, query: dict[str, str]) -> dict[str, Any]:
        start, end = (datetime.fromisoformat(query[k]) for k in ("startDate", "endDate"))
        posts = [
            dict(post)
            for post in self._visible()
            if start <= datetime.fromisoformat(post["publishDate"]) <= end
        ]
        for post in posts:
            if self.old_version or query.get("includeAttachments") != "true":
                del post["attachments"]
            if self.old_version:
                del post["settings"]
        return {"posts": posts, "total": len(posts), "hasMore": False}

    def _visible(self) -> list[dict[str, Any]]:
        """Posts of a removed channel, or of another account, are hidden."""
        known = {channel["id"] for channel in self.channels}
        return [post for post in self.posts if post["integration"]["id"] in known]

    def _delete(self, post_id: str) -> dict[str, str]:
        if not any(post["id"] == post_id for post in self._visible()):
            raise Refused(404, {"message": "Post not found", "statusCode": 404})
        self.posts = [post for post in self.posts if post["id"] != post_id]
        return {"id": post_id}

    # -- HTTP --------------------------------------------------------------

    def _handler(fake: FakePostiz) -> type[BaseHTTPRequestHandler]:  # noqa: N805
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_: Any) -> None:
                pass

            def _serve(self) -> None:
                url = urlsplit(self.path)
                # Read first, as a client that is still sending misses the answer.
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if not url.path.startswith(fake.prefix + "/"):
                    self._reply(404, "<html>Not here</html>", {})
                    return
                path = url.path.removeprefix(fake.prefix)
                call = f"{self.command} /{path.split('/')[1]}"
                fake.calls.append(call)
                query = {name: values[0] for name, values in parse_qs(url.query).items()}
                try:
                    if self.headers.get("Authorization") != fake.key:
                        raise Refused(401, {"msg": "Invalid API key"})
                    headers = fake._count_post(call)
                    if fake._spring(call, "received", self):
                        return
                    answer = fake.handle(call, path, query, body)
                    if fake._spring(call, "handled", self):
                        return
                    self._reply(200, answer, headers)
                except Refused as refused:
                    self._reply(refused.status, refused.body, refused.headers)

            do_GET = do_POST = do_DELETE = _serve  # noqa: N815

            def _reply(self, status: int, answer: Any, headers: dict[str, str]) -> None:
                data = (answer if isinstance(answer, str) else json.dumps(answer)).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        return Handler

    def _count_post(self, call: str) -> dict[str, str]:
        if call != "POST /posts" or self.limit is None:
            return {}
        used = self.count(call)
        if used > self.limit:
            raise Refused(429, {"message": "ThrottlerException"}, {"Retry-After": "1800"})
        return {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(self.limit - used),
            "X-RateLimit-Reset": "3000",
        }

    def _spring(self, call: str, phase: Phase, handler: BaseHTTPRequestHandler) -> bool:
        waiting = self._traps.get((call, phase))
        if not waiting:
            return False
        trap = waiting.pop(0)
        if isinstance(trap, Refused):
            raise trap
        if trap is not None:
            trap()
        # With this option, closing resets the connection instead of ending it neatly.
        linger = struct.pack("ii", 1, 0)
        handler.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
        handler.connection.close()
        handler.close_connection = True
        return True


def install() -> None:
    """For the interface tests: the cloud address leads to a fake, never to Postiz."""
    from trendknip.publish import address

    address.CLOUD_URL = FakePostiz().start().url
