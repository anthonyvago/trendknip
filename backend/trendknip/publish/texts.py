"""The texts of a clip in the shape that fits a platform."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .providers import PROVIDERS, clean, text_length

#: More only pushes the text away. #Shorts is not one of them: YouTube decides by the
#: shape and the length of a video what a Short is (SPECIFICATION.md, 9.4).
MOST_HASHTAGS = 3

_NOT_IN_HASHTAG = re.compile(r"[^\w]")


@dataclass(frozen=True)
class Suggestion:
    #: Empty where the platform has no title.
    title: str
    #: Ends with the attribution when the rights require it. Without hashtags.
    content: str
    hashtags: list[str]
    attribution: str


def suggest(
    provider: str,
    *,
    title: str,
    description: str,
    hashtags: list[str],
    attribution: str = "",
) -> Suggestion:
    limits = PROVIDERS[provider]
    description, attribution = clean(description, limits), clean(attribution, limits)
    title = clean(title, limits)

    if limits.title_limit is not None:
        lines = [description or title]
        title = shorten(title or description, limits.title_limit)
    else:
        # No field for a title here, so it opens the text.
        lines = [title, description if description.casefold() != title.casefold() else ""]
        title = ""

    # Attribution goes last and stays whole; the rest makes room for it.
    ending = f"\n\n{attribution}" if attribution else ""
    body = "\n\n".join(line for line in lines if line)
    body = shorten(body, limits.text_limit - text_length(ending))
    return Suggestion(
        title=title,
        content=(body + ending).strip(),
        hashtags=_as_hashtags(hashtags),
        attribution=attribution,
    )


def _as_hashtags(words: list[str]) -> list[str]:
    tags = (_NOT_IN_HASHTAG.sub("", word) for word in words)
    return [f"#{tag}" for tag in dict.fromkeys(tags) if tag][:MOST_HASHTAGS]


def shorten(text: str, limit: int) -> str:
    """Cut at a word when the text is too long."""
    if text_length(text) <= limit:
        return text
    room = max(limit - 1, 0) * 2
    cut = text.encode("utf-16-le")[:room].decode("utf-16-le", "ignore")
    if not text[len(cut)].isspace() and len(cut.split()) > 1:
        cut = cut.rsplit(maxsplit=1)[0]
    return f"{cut.rstrip()}…" if cut else ""
