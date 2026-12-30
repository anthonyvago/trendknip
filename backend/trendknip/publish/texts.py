"""A first version of title, text, and hashtags, without AI."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .providers import PROVIDERS, text_length

#: Common words of at least five letters that say nothing about the subject.
_COMMON = {
    "nl": """
        alleen alles altijd anders beetje bijna buiten daarna daarom daarvan degene
        denken dezelfde dingen doordat echter eigenlijk elkaar enkele ergens gewoon
        gezegd graag hebben helemaal hierbij hoeveel iedereen iemand inderdaad jullie
        kijken komen krijgen kunnen laten maken manier meest mensen misschien moeten
        mogen moment natuurlijk nooit omdat onder ongeveer precies samen staan steeds
        tegen terug terwijl tussen vanaf vandaag verder verschillende vinden volgens
        vooral voordat vragen waarom wanneer waren weinig welke werden werkt weten
        willen worden wordt zeggen zelfs zichzelf zitten zoals zouden zullen
    """,
    "en": """
        about above actually after again against almost along already although always
        another anybody anything around because become before being believe below better
        between could different doing during either enough every everybody everyone
        everything first getting going gonna great happen having herself himself however
        instead itself kinda later least little maybe might myself never nothing often
        other others ourselves people please pretty probably quite rather really right
        saying should since someone something sometimes still stuff taking talking their
        themselves there these thing things think thinking those though through today
        together under until using wanna wanted wants whatever where whether which while
        whole whose within without would years yourself
    """,
}
_COMMON_WORDS = {language: frozenset(words.split()) for language, words in _COMMON.items()}

_WORD = re.compile(r"[^\W\d_]+")
_IN_TITLE = 3


@dataclass(frozen=True)
class Suggestion:
    title: str
    #: Ends with the attribution when the rights require it. Without hashtags.
    content: str
    hashtags: list[str]
    attribution: str


def suggest(
    provider: str,
    *,
    title: str,
    hook: str,
    transcript: str,
    language: str,
    attribution: str = "",
) -> Suggestion:
    limits = PROVIDERS[provider]
    allowed = str.maketrans("", "", limits.forbidden)
    title, hook, attribution = (
        " ".join(text.translate(allowed).split()) for text in (title, hook, attribution)
    )

    if limits.title_limit is not None:
        title = title or hook
        lines = [hook or title]
        title = shorten(title, limits.title_limit)
    else:
        # No field for a title here, so it opens the text.
        lines = [title, hook if hook.casefold() != title.casefold() else ""]
        title = ""

    # Attribution goes last and stays whole; the rest makes room for it.
    ending = f"\n\n{attribution}" if attribution else ""
    body = "\n\n".join(line for line in lines if line)
    body = shorten(body, limits.text_limit - text_length(ending))
    return Suggestion(
        title=title,
        content=(body + ending).strip(),
        hashtags=hashtags(f"{title} {body}", transcript, language, limits.hashtags),
        attribution=attribution,
    )


def shorten(text: str, limit: int) -> str:
    """Cut at a word when the text is too long."""
    if text_length(text) <= limit:
        return text
    room = max(limit - 1, 0) * 2
    cut = text.encode("utf-16-le")[:room].decode("utf-16-le", "ignore")
    if not text[len(cut)].isspace() and len(cut.split()) > 1:
        cut = cut.rsplit(maxsplit=1)[0]
    return f"{cut.rstrip()}…" if cut else ""


def hashtags(headline: str, transcript: str, language: str, count: int) -> list[str]:
    """Words that come back often, with more weight for those in the headline."""
    common = _COMMON_WORDS.get(language[:2].lower())
    # Without a list of common words, only long words are likely to mean something.
    shortest = 5 if common else 8

    def subjects(text: str) -> list[str]:
        words = (word.casefold() for word in _WORD.findall(text))
        return [w for w in words if len(w) >= shortest and w not in (common or ())]

    scores = Counter(subjects(transcript))
    # Once is chance, unless the headline mentions it too.
    scores = Counter({word: n for word, n in scores.items() if n > 1})
    for word in dict.fromkeys(subjects(headline)):
        scores[word] += _IN_TITLE
    return [f"#{word}" for word, _ in scores.most_common(count)]
