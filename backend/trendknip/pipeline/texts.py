"""Titles and other texts of a clip, for viewers.

A text is a whole phrase or it is left out: "Two years later I bought the company back
for…" helps nobody. And it does not give the ending away.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .language import Sentence, plain, word_set
from .numbers import invented, numbers_in

MAX_TITLES = 3
MAX_TITLE = 60
MAX_OPENING_TEXT = 45
MAX_DESCRIPTION = 300
MAX_HASHTAGS = 3
MAX_HASHTAG = 30

#: The start of a part that can be left out. A comma and similar marks count too.
_JOINTS = word_set(
    "and but because so while when if until which who than or en maar want omdat dus "
    "terwijl toen als totdat zodat waardoor dan of"
)
#: What follows these can mostly be left out as well.
_LOOSE_JOINTS = word_set("in on at with for from during in op met voor tijdens bij van")
#: A phrase that starts with one of these needs its second half.
_HALF = word_set(
    "when if because while although since until as als toen omdat terwijl hoewel zodra "
    "sinds totdat voordat before after nadat"
)
#: No phrase ends with these.
_DANGLING = _JOINTS | word_set(
    "the a an of to in on at for with that my your his her their our is are was were i "
    "you he she it we they de het een van naar op voor met dat die mijn je jouw zijn haar "
    "hun onze is ben was waren ik jij hij zij wij te om bij aan uit"
)
#: Words that start an item of a list.
_ITEMS = word_set("number first second third one nummer eerste tweede derde een één eén")
_MIN_WORDS = 3
#: A link in a text by an AI is never one the user asked for.
_ADDRESS = re.compile(
    r"https?:|www\.|\b[\w-]+\.(?:com|net|org|info|biz|nl|be|de|eu|io|co|tv|me|ai|app|example)\b",
    re.I,
)
_END_MARKS = " .,;:–—-…"


@dataclass
class Texts:
    titles: list[str] = field(default_factory=list)
    opening_text: str = ""
    description: str = ""
    hashtags: list[str] = field(default_factory=list)


def whole_phrase(text: str, limit: int) -> str | None:
    """The text, or the longest first part of it that stands on its own."""
    # Whisper writes "co -pilot" now and then.
    words = re.sub(r"(\w) -(\w)", r"\1-\2", " ".join(text.split())).strip('"“”„«» ').split()
    everything = " ".join(words).rstrip(_END_MARKS)
    if words and len(everything) <= limit:
        return everything
    if not words or plain(words[0]) in _HALF:
        return None
    for joints in (_JOINTS, _LOOSE_JOINTS):
        for count in range(len(words) - 1, _MIN_WORDS - 1, -1):
            if not (words[count - 1][-1] in ",;:–—" or plain(words[count]) in joints):
                continue
            phrase = " ".join(words[:count]).rstrip(_END_MARKS)
            if len(phrase) <= limit and plain(words[count - 1]) not in _DANGLING:
                return phrase
    return None


def without_ai(inside: Sequence[Sentence]) -> Texts:
    """Texts in the words of the speaker. ``inside`` are the sentences of the clip."""
    opening, ending = inside[0], inside[-1]
    # The last sentences are the point, which a viewer should hear and not read first.
    before_the_end = inside[1 : -2 if len(inside) > 3 else -1]
    strong = sorted(
        (s for s in before_the_end if _works_alone(s)),
        key=lambda s: (-s.count(s.vocabulary.strong) - s.numbers - 2 * s.is_question, s.first),
    )
    titles = unique(
        whole_phrase(sentence.text, MAX_TITLE)
        for sentence in (opening, *strong)
        if len(sentence.plain) >= _MIN_WORDS
    )
    if not titles:
        titles = [_first_words(opening.text)]

    description = ""
    for sentence in inside if len(inside) == 1 else inside[:-1]:
        longer = f"{description} {sentence.text}".strip()
        if len(longer) > MAX_DESCRIPTION or (description and sentence is ending):
            break
        description = longer
    return Texts(
        titles=titles[:MAX_TITLES],
        opening_text=whole_phrase(opening.text, MAX_OPENING_TEXT) or "",
        description=description,
    )


def _works_alone(sentence: Sentence) -> bool:
    is_item = plain(sentence.words[0].text) in _ITEMS | sentence.vocabulary.numbers
    return not (sentence.says_nothing or sentence.warm_up or sentence.leans_on_before or is_item)


def _first_words(text: str) -> str:
    """The last resort for a speaker who never pauses: as many words as fit."""
    words: list[str] = []
    for word in text.split():
        if len(" ".join([*words, word])) > MAX_TITLE:
            break
        words.append(word)
    while len(words) > 1 and plain(words[-1]) in _DANGLING:
        words.pop()
    return " ".join(words).rstrip(_END_MARKS) or text[:MAX_TITLE]


def checked(given: Texts, inside: Sequence[Sentence]) -> Texts:
    """What an AI wrote, without what is unusable. Gaps are filled in without AI."""
    own = without_ai(inside)
    said = numbers_in(" ".join(sentence.text for sentence in inside))

    def usable(text: str) -> bool:
        return not (
            _ADDRESS.search(text)
            or any(invented(text, said))
            or (len(inside) > 1 and _gives_away(text, inside))
        )

    titles = unique(whole_phrase(title, MAX_TITLE) for title in given.titles if usable(title))
    opening_text = whole_phrase(given.opening_text, MAX_OPENING_TEXT) or ""
    # The rest of a description still makes sense without one of its sentences.
    lines = re.split(r"(?<=[.!?])\s+", " ".join(given.description.split()))
    description = " ".join(line for line in lines if usable(line))
    return Texts(
        titles=(titles or own.titles)[:MAX_TITLES],
        opening_text=(opening_text if usable(opening_text) else "") or own.opening_text,
        description=_whole_sentences(description, MAX_DESCRIPTION) or own.description,
        hashtags=clean_hashtags(tag for tag in given.hashtags if not _ADDRESS.search(tag)),
    )


def _gives_away(text: str, inside: Sequence[Sentence]) -> bool:
    """It says what is only heard in the last sentence."""
    ending = inside[-1]
    before = {subject for sentence in inside[:-1] for subject in sentence.subjects}
    about = {w[:6] for word in text.split() if len(w := plain(word)) > 3} - {
        w[:6] for w in ending.vocabulary.common
    }
    new = about & (ending.subjects - before)
    return len(new) >= 2 or (bool(new) and len(about & ending.subjects) >= 0.6 * len(about))


def _whole_sentences(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    end = max(text.rfind(mark, 0, limit) for mark in (". ", "! ", "? "))
    return text[: end + 1]


def clean_hashtags(given: Iterable[str]) -> list[str]:
    """One word each, without the #."""
    tags = (re.sub(r"[^\w]", "", tag) for tag in given)
    return unique(tag for tag in tags if 2 <= len(tag) <= MAX_HASHTAG and not tag.isdigit())[
        :MAX_HASHTAGS
    ]


def unique(texts: Iterable[str | None]) -> list[str]:
    found: dict[str, str] = {}
    for text in texts:
        if text:
            found.setdefault(text.casefold(), text)
    return list(found.values())
