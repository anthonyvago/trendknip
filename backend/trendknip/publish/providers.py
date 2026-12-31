"""What each platform accepts, as Postiz checks it (SPECIFICATION.md, 9.2).

Only the platforms below are supported. Postiz knows about thirty, but each has
its own required settings and limits for video. A guess would pass here and then
fail after the upload, or worse, at the moment of publishing.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

#: Allowed values per required setting. Postiz also requires them for drafts.
Choices = Mapping[str, tuple[Any, ...]]

_YES_NO = (True, False)

_INSTAGRAM: Choices = {"post_type": ("post", "story")}
_TIKTOK: Choices = {
    "privacy_level": (
        "PUBLIC_TO_EVERYONE",
        "MUTUAL_FOLLOW_FRIENDS",
        "FOLLOWER_OF_CREATOR",
        "SELF_ONLY",
    ),
    "duet": _YES_NO,
    "stitch": _YES_NO,
    "comment": _YES_NO,
    "brand_content_toggle": _YES_NO,
    "brand_organic_toggle": _YES_NO,
    "content_posting_method": ("DIRECT_POST", "UPLOAD"),
}


@dataclass(frozen=True)
class Provider:
    text_limit: int
    #: None when the platform has no separate title for a video.
    title_limit: int | None = None
    required: Choices = field(default_factory=dict)
    #: Characters the platform refuses in the title and the text.
    forbidden: str = ""
    hashtags: int = 3


PROVIDERS: dict[str, Provider] = {
    "youtube": Provider(
        text_limit=5000,
        title_limit=100,
        required={"type": ("public", "private", "unlisted")},
        forbidden="<>",
    ),
    "instagram": Provider(text_limit=2200, required=_INSTAGRAM, hashtags=5),
    "instagram-standalone": Provider(text_limit=2200, required=_INSTAGRAM, hashtags=5),
    "tiktok": Provider(text_limit=2000, required=_TIKTOK, hashtags=5),
    # TikTok through its API for businesses; Postiz can move channels to it.
    "tiktok-business": Provider(text_limit=2200, required=_TIKTOK, hashtags=5),
    "facebook": Provider(text_limit=63206, hashtags=2),
    "linkedin": Provider(text_limit=3000),
    "linkedin-page": Provider(text_limit=3000),
}


def text_length(text: str) -> int:
    """Length as Postiz counts it: UTF-16 units, so most emoji count as two."""
    return len(text.encode("utf-16-le")) // 2


def clean(line: str, provider: Provider) -> str:
    """One line of text, without what the platform refuses."""
    allowed = str.maketrans("", "", provider.forbidden)
    return " ".join(line.translate(allowed).split())


def invalid_settings(provider: str, settings: dict[str, Any]) -> list[str]:
    """Names of required settings that are missing or have a value Postiz refuses."""
    return [
        name
        for name, allowed in PROVIDERS[provider].required.items()
        if not any(_same(settings.get(name), value) for value in allowed)
    ]


def _same(given: Any, allowed: Any) -> bool:
    # 1 == True in Python, but Postiz wants a real boolean.
    return type(given) is type(allowed) and given == allowed


def post_settings(provider: str, title: str, settings: dict[str, Any]) -> dict[str, Any]:
    """The settings object of a post. Only settings we know are passed on."""
    known = PROVIDERS[provider]
    result: dict[str, Any] = {"__type": provider}
    result |= {name: settings[name] for name in known.required}
    if known.title_limit is not None:
        result["title"] = title
    if provider.startswith("tiktok"):
        # Required by Postiz, but it only affects photos.
        result["autoAddMusic"] = "no"
    return result
