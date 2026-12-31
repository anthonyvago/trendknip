"""What the app knows about spoken Dutch and English, without AI.

Only lists of common words and the shape of sentences. It understands nothing of what is
said; ``quick`` and ``openings`` use it to tell a strong sentence from a weak one.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property

from .transcript import Transcript, Word

#: Speakers without punctuation, or a model that leaves it out, would otherwise give one
#: endless sentence.
MAX_SENTENCE_WORDS = 40
#: A pause this long ends a sentence even without punctuation.
SENTENCE_PAUSE_S = 1.0


@dataclass(frozen=True)
class Vocabulary:
    #: Sounds and words that say nothing at the start of a sentence.
    fillers: frozenset[str]
    #: Words at the start that need what was said before.
    leaning: frozenset[str]
    #: Words that stand for a person or thing named before.
    references: frozenset[str]
    #: "It", which only leans on what came before in a short sentence.
    it: str
    #: Greetings, and talk about the channel.
    housekeeping: frozenset[str]
    #: Pieces of sentences that mean the same: nothing of interest follows.
    empty_phrases: tuple[str, ...]


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


DUTCH = Vocabulary(
    fillers=_words("eh ehm uh um uhm hm nou ja oke oké goed dus zo kijk luister enfin afijn"),
    leaning=_words("en maar want of ook daarom daardoor daarna toen dan bovendien waardoor"),
    references=_words("hij zij ze hem hen hun die dat deze daar"),
    it="het",
    housekeeping=_words(
        "welkom hallo hoi goedemorgen goedemiddag goedenavond abonneer abonneren sponsor "
        "gesponsord kanaal aflevering kortingscode linkje reclame"
    ),
    empty_phrases=(
        "zoals ik al zei",
        "zoals ik net zei",
        "weet je wel",
        "vergeet niet te",
        "vandaag gaan we",
        "we gaan vandaag",
        "bedankt voor het kijken",
        "tot de volgende",
        "even kijken",
    ),
)

ENGLISH = Vocabulary(
    fillers=_words("eh er uh um uhm hm well yeah yes ok okay so right anyway alright like"),
    leaning=_words("and but because or also then therefore plus which whereas"),
    references=_words("he she they him them that those these there"),
    it="it",
    housekeeping=_words(
        "welcome hello hi hey morning subscribe sponsor sponsored channel episode discount "
        "link advertisement"
    ),
    empty_phrases=(
        "like i said",
        "as i said",
        "as i mentioned",
        "you know",
        "sort of",
        "today we are",
        "today we're",
        "thanks for watching",
        "see you next",
        "do not forget to",
        "don't forget to",
        "let me see",
    ),
)

BOTH = Vocabulary(
    fillers=DUTCH.fillers | ENGLISH.fillers,
    leaning=DUTCH.leaning | ENGLISH.leaning,
    references=DUTCH.references | ENGLISH.references,
    it="it",
    housekeeping=DUTCH.housekeeping | ENGLISH.housekeeping,
    empty_phrases=DUTCH.empty_phrases + ENGLISH.empty_phrases,
)


def vocabulary(language: str) -> Vocabulary:
    return {"nl": DUTCH, "en": ENGLISH}.get(language, BOTH)


_NOT_WORD = re.compile(r"[^\w'’]+")


def plain(text: str) -> str:
    """A word without punctuation and capitals."""
    return _NOT_WORD.sub("", text).replace("’", "'").strip("'").lower()


@dataclass(frozen=True)
class Sentence:
    first: int
    last: int
    words: tuple[Word, ...]
    vocabulary: Vocabulary

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return max(self.words[-1].end, self.words[0].start)

    @cached_property
    def text(self) -> str:
        return " ".join(word.text.strip() for word in self.words)

    @cached_property
    def plain(self) -> tuple[str, ...]:
        return tuple(text for word in self.words if (text := plain(word.text)))

    @cached_property
    def is_question(self) -> bool:
        return "?" in self.words[-1].text

    @cached_property
    def has_filler(self) -> bool:
        """It starts with nothing, or is about nothing: a greeting, or the channel."""
        said = " ".join(self.plain)
        return (
            not self.plain
            or self.plain[0] in self.vocabulary.fillers
            or bool(self.vocabulary.housekeeping & set(self.plain))
            or any(phrase in said for phrase in self.vocabulary.empty_phrases)
        )

    @cached_property
    def leans_on_before(self) -> bool:
        """Whoever starts here misses who or what this is about."""
        rest = [text for text in self.plain if text not in self.vocabulary.fillers]
        if not rest:
            return False
        return rest[0] in self.vocabulary.leaning | self.vocabulary.references or (
            rest[0] == self.vocabulary.it and len(rest) <= 4
        )


def sentences(transcript: Transcript) -> list[Sentence]:
    known = vocabulary(transcript.language)
    return [
        Sentence(first, last, tuple(transcript.words[first : last + 1]), known)
        for first, last in _ranges(transcript.words)
    ]


def _ranges(words: list[Word]) -> Iterator[tuple[int, int]]:
    first = 0
    for index, word in enumerate(words):
        if (
            index == len(words) - 1
            or word.ends_sentence
            or words[index + 1].start - word.end >= SENTENCE_PAUSE_S
            or index - first + 1 >= MAX_SENTENCE_WORDS
        ):
            yield first, index
            first = index + 1
