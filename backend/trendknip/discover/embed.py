"""A local page around the official YouTube player.

YouTube refuses to play (error 153) when the embedding page does not identify
itself with a ``Referer`` header, and pages with an address like ``tauri://`` send
none. A page from the local server does. See "API Client Identity and Credentials"
in the Required Minimum Functionality of the YouTube API Services.
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Iterable
from urllib.parse import urlencode

PLAYER_ORIGIN = "https://www.youtube-nocookie.com"
#: YouTube asks for the identifier of the app in the form of an address.
APP_IDENTITY = "https://app.trendknip.desktop"

_STYLE = "html,body,iframe{margin:0;width:100%;height:100%;border:0;background:#000;display:block}"
_STYLE_HASH = base64.b64encode(hashlib.sha256(_STYLE.encode()).digest()).decode()


def headers(app_origins: Iterable[str]) -> dict[str, str]:
    policy = {
        "default-src": "'none'",
        "style-src": f"'sha256-{_STYLE_HASH}'",
        "frame-src": PLAYER_ORIGIN,
        "frame-ancestors": " ".join(sorted(app_origins)),
        "base-uri": "'none'",
        "form-action": "'none'",
    }
    return {
        "Content-Security-Policy": "; ".join(f"{name} {value}" for name, value in policy.items()),
        # Sends only http://127.0.0.1:<port>, never the signed path.
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }


def page(video_id: str, language: str | None) -> str:
    """The page for a video ID that has already been checked."""
    parameters = {"rel": "0", "playsinline": "1", "widget_referrer": APP_IDENTITY}
    if language:
        parameters["hl"] = language
    address = f"{PLAYER_ORIGIN}/embed/{video_id}?{urlencode(parameters)}".replace("&", "&amp;")
    return (
        '<!doctype html><html><head><meta charset="utf-8"><title>YouTube</title>'
        f"<style>{_STYLE}</style></head><body>"
        f'<iframe src="{address}" title="YouTube"'
        ' allow="fullscreen; encrypted-media; picture-in-picture" allowfullscreen></iframe>'
        "</body></html>"
    )
