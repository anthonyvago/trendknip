"""How English is pronounced, in the alphabet of misaki that the voices of Kitten learned.

The dictionary and the rules for its words come from misaki 0.9.4 by hexgrad (Apache-2.0,
https://github.com/hexgrad/misaki), and the order of the dictionaries from kittenml
(Apache-2.0). Changed: misaki asks spaCy for the kind of each word, and torch for words that it
does not know. Here the small tagger that comes with Pokka (Apache-2.0) does the first and
:mod:`.letters` the second, so the app needs neither. Numbers are words already, see
:mod:`.spoken`. See THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .letters import Speller

type Entry = str | dict[str, str | None]


class Tagger(Protocol):
    """Gives each word its kind: NN, VBD, and so on."""

    def tag(self, tokens: list[str]) -> list[str]: ...


PRIMARY, SECONDARY = "ˈ", "ˌ"
_STRESSES = SECONDARY + PRIMARY
_DIPHTHONGS = frozenset("AIOQWYʤʧ")
_VOWELS = frozenset("AIOQWYaiuæɑɒɔəɛɜɪʊʌᵻ")
_CONSONANTS = frozenset("bdfhjklmnpstvwzðŋɡɹɾʃʒʤʧθ")
_TAUS = frozenset("AIOWYiuæɑəɛɪɹʊʌ")
_PUNCTUATION = frozenset(';:,.!?—…"“”')
_PAUSES = _PUNCTUATION - frozenset('"“”')
_JUNK = frozenset("',-._‘’/")
#: For a word in capitals, and for one that starts with a capital.
_CAPITAL_STRESS = (0.5, 2)

_UPPER = "A-ZÀ-ÖØ-Þ"
_LOWER = "a-zß-öø-ÿ"
_LETTER = _UPPER + _LOWER
#: "iPhone" and "PowerPoint" are two words, and "AIs" is one.
_PARTS = re.compile(
    rf"^'+|[{_UPPER}](?=[{_UPPER}][{_LOWER}])|[-_]+|'{{2,}}"
    rf"|[{_LETTER}]*?(?:'[{_LETTER}])*?[{_LOWER}](?=[{_UPPER}])"
    rf"|[{_LETTER}]+(?:'[{_LETTER}])*|[^-_{_LETTER}']|'+$"
)
_TOKENS = re.compile(rf"[{_LETTER}]+(?:['.&][{_LETTER}]+)*'?|[^\s{_LETTER}]")
#: How the tagger learned to read "don't" and "it's".
_JOINED = re.compile(r"(?i)^(.+?)(n't|'(?:s|re|ve|ll|d|m))$")


@dataclass
class Token:
    text: str
    tag: str = ""
    #: Whether a space follows.
    spaced: bool = False
    sound: str | None = None
    #: Number of the written word that it belongs to.
    word: int = 0


@dataclass(frozen=True)
class Ahead:
    """What comes after a word, which decides how "the" and "to" sound."""

    vowel: bool | None = None
    to: bool = False


def _weight(sound: str | None) -> int:
    return sum(2 if c in _DIPHTHONGS else 1 for c in sound or "")


def stressed(sound: str, stress: float | None) -> str:
    def before_vowel(text: str) -> str:
        placed: list[tuple[float, str]] = list(enumerate(text))
        for index, mark in enumerate(text):
            if mark in _STRESSES:
                vowel = next(j for j, c in enumerate(text[index:], index) if c in _VOWELS)
                placed[index] = (vowel - 0.5, mark)
        return "".join(c for _, c in sorted(placed))

    if stress is None:
        return sound
    marked = any(mark in sound for mark in _STRESSES)
    if stress < -1:
        return sound.replace(PRIMARY, "").replace(SECONDARY, "")
    if stress == -1 or (stress in (0, -0.5) and PRIMARY in sound):
        return sound.replace(SECONDARY, "").replace(PRIMARY, SECONDARY)
    if not marked and not any(c in _VOWELS for c in sound):
        return sound
    if stress in (0, 0.5, 1) and not marked:
        return before_vowel(SECONDARY + sound)
    if stress >= 1 and PRIMARY not in sound and SECONDARY in sound:
        return sound.replace(SECONDARY, PRIMARY)
    if stress > 1 and not marked:
        return before_vowel(PRIMARY + sound)
    return sound


def _kind(tag: str | None) -> str | None:
    for start, kind in (("VB", "VERB"), ("NN", "NOUN"), ("RB", "ADV"), ("JJ", "ADJ")):
        if tag and tag.startswith(start):
            return kind
    return tag


class Dictionary:
    """The words that are known, with their endings."""

    def __init__(self, words: dict[str, Entry]) -> None:
        grown: dict[str, Entry] = {}
        for word, sound in words.items():
            if len(word) > 1:
                if word == word.lower():
                    grown.setdefault(word.capitalize(), sound)
                elif word == word.lower().capitalize():
                    grown.setdefault(word.lower(), sound)
        self.words = {**grown, **words, **_SPECIAL}

    def say(self, word: str, tag: str, ahead: Ahead) -> str | None:
        word = unicodedata.normalize("NFKC", word.replace("‘", "'").replace("’", "'"))
        stress = None if word == word.lower() else _CAPITAL_STRESS[word == word.upper()]
        return self._word(word, tag, stress, ahead)

    def _word(self, word: str, tag: str, stress: float | None, ahead: Ahead) -> str | None:
        if (sound := self._special(word, tag, stress, ahead)) is not None:
            return sound
        lower = word.lower()
        endings = (self._with_s, self._with_ed, self._with_ing)
        if (
            len(word) > 1
            and word.replace("'", "").isalpha()
            and word != lower
            and (tag != "NNP" or len(word) > 7)
            and word not in self.words
            and (word == word.upper() or word[1:] == word[1:].lower())
            and (lower in self.words or any(say(lower, tag, stress, ahead) for say in endings))
        ):
            word = lower
        if self._knows(word):
            return self._look_up(word, tag, stress, ahead)
        if word.endswith("s'") and self._knows(f"{word[:-2]}'s"):
            return self._look_up(f"{word[:-2]}'s", tag, stress, ahead)
        if word.endswith("'") and self._knows(word[:-1]):
            return self._look_up(word[:-1], tag, stress, ahead)
        return (
            self._with_s(word, tag, stress, ahead)
            or self._with_ed(word, tag, stress, ahead)
            or self._with_ing(word, tag, 0.5 if stress is None else stress, ahead)
        )

    def _special(self, word: str, tag: str, stress: float | None, ahead: Ahead) -> str | None:
        lower = word.lower()
        is_short = len(max(word.split("."), key=len)) < 3
        if is_short and "." in word.strip(".") and word.replace(".", "").isalpha():
            return self._spelled(word)
        if word in ("a", "A"):
            return "ɐ" if tag == "DT" else "ˈA"
        if lower == "am":
            if tag.startswith("NN"):
                return self._spelled(word)
            full = ahead.vowel is None or word != "am" or bool(stress and stress > 0)
            return str(self.words["am"]) if full else "ɐm"
        if lower == "an":
            return self._spelled(word) if word == "AN" and tag.startswith("NN") else "ɐn"
        if word == "I" and tag == "PRP":
            return f"{SECONDARY}I"
        if lower == "by" and _kind(tag) == "ADV":
            return "bˈI"
        if word in ("to", "To") or (word == "TO" and tag in ("TO", "IN")):
            return {None: "tu", False: "tə", True: "tʊ"}[ahead.vowel]
        if word in ("in", "In") or (word == "IN" and tag != "NNP"):
            return f"{PRIMARY if ahead.vowel is None or tag != 'IN' else ''}ɪn"
        if word in ("the", "The") or (word == "THE" and tag == "DT"):
            return "ði" if ahead.vowel else "ðə"
        if lower == "used":
            return "jˈust" if tag in ("VBD", "JJ") and ahead.to else "jˈuzd"
        return None

    def _knows(self, word: str) -> bool:
        if word in self.words:
            return True
        if not (word.isalpha() and word.isascii()):
            return False
        if len(word) == 1 or (word == word.upper() and word.lower() in self.words):
            return True
        return word[1:] == word[1:].upper()

    def _spelled(self, word: str) -> str | None:
        names = [self.words.get(c.upper()) for c in word if c.isalpha()]
        if not names or not all(isinstance(name, str) for name in names):
            return None
        sound = stressed("".join(str(name) for name in names), 0)
        return PRIMARY.join(sound.rsplit(SECONDARY, 1))

    def _look_up(
        self, word: str, tag: str | None, stress: float | None, ahead: Ahead
    ) -> str | None:
        is_name = False
        if word == word.upper() and word not in self.words:
            word = word.lower()
            is_name = tag == "NNP"
        entry = self.words.get(word)
        if isinstance(entry, dict):
            if ahead.vowel is None and "None" in entry:
                tag = "None"
            elif tag not in entry:
                tag = _kind(tag)
            entry = entry.get(tag or "", entry["DEFAULT"])
        weak = entry is None or (is_name and PRIMARY not in entry)
        if weak and (spelled := self._spelled(word)) is not None:
            return spelled
        return stressed(entry, stress) if entry is not None else None

    def _with_s(self, word: str, tag: str, stress: float | None, ahead: Ahead) -> str | None:
        if len(word) < 3 or not word.endswith("s"):
            return None
        if not word.endswith("ss") and self._knows(word[:-1]):
            stem = word[:-1]
        elif (
            word.endswith("'s")
            or (len(word) > 4 and word.endswith("es") and not word.endswith("ies"))
        ) and self._knows(word[:-2]):
            stem = word[:-2]
        elif len(word) > 4 and word.endswith("ies") and self._knows(f"{word[:-3]}y"):
            stem = f"{word[:-3]}y"
        else:
            return None
        sound = self._look_up(stem, tag, stress, ahead)
        if not sound:
            return None
        return sound + ("s" if sound[-1] in "ptkfθ" else "ᵻz" if sound[-1] in "szʃʒʧʤ" else "z")

    def _with_ed(self, word: str, tag: str, stress: float | None, ahead: Ahead) -> str | None:
        if len(word) < 4 or not word.endswith("d"):
            return None
        if not word.endswith("dd") and self._knows(word[:-1]):
            stem = word[:-1]
        elif (
            len(word) > 4
            and word.endswith("ed")
            and not word.endswith("eed")
            and self._knows(word[:-2])
        ):
            stem = word[:-2]
        else:
            return None
        sound = self._look_up(stem, tag, stress, ahead)
        if not sound:
            return None
        if sound[-1] in "pkfθʃsʧ":
            return f"{sound}t"
        if sound[-1] == "d":
            return f"{sound}ᵻd"
        if sound[-1] != "t":
            return f"{sound}d"
        if len(sound) < 2:
            return f"{sound}ɪd"
        return f"{sound[:-1]}ɾᵻd" if sound[-2] in _TAUS else f"{sound}ᵻd"

    def _with_ing(self, word: str, tag: str, stress: float | None, ahead: Ahead) -> str | None:
        if len(word) < 5 or not word.endswith("ing"):
            return None
        if len(word) > 5 and self._knows(word[:-3]):
            stem = word[:-3]
        elif self._knows(f"{word[:-3]}e"):
            stem = f"{word[:-3]}e"
        elif (
            len(word) > 5
            and re.search(r"([bcdgklmnprstvxz])\1ing$|cking$", word)
            and self._knows(word[:-4])
        ):
            stem = word[:-4]
        else:
            return None
        sound = self._look_up(stem, tag, stress, ahead)
        if not sound:
            return None
        if len(sound) > 1 and sound[-1] == "t" and sound[-2] in _TAUS:
            return f"{sound[:-1]}ɾɪŋ"
        return f"{sound}ɪŋ"


#: Where the dictionary that comes with Pokka differs from that of misaki.
_SPECIAL: dict[str, Entry] = {
    "A": "ˈA",
    "a": "A",
    "lead": {"DEFAULT": "lˈid", "NOUN": "lˈɛd"},
    "Polish": "pˈOlɪʃ",
    "polish": "pˈɑlɪʃ",
    "resume": "ɹəzˈum",
    "row": "ɹˈO",
    "sewer": "sˈuəɹ",
}


class English:
    """Text to sounds."""

    def __init__(self, dictionary: Path, tagger: Tagger, names: Path, speller: Speller) -> None:
        with gzip.open(dictionary, "rt", encoding="utf-8") as file:
            self.dictionary = Dictionary(json.load(file))
        self._names: dict[str, str] = json.loads(names.read_text(encoding="utf-8"))
        self._tagger, self._speller = tagger, speller

    def __call__(self, words: Sequence[str]) -> list[Token]:
        """``words`` are written words, each as it is said. A token knows which it is from."""
        tokens: list[Token] = []
        for number, word in enumerate(words):
            found = [Token(text, word=number) for text in _TOKENS.findall(_plain(word))]
            ends = {m.end() for m in re.finditer(r"\S+", _plain(word))}
            at = 0
            for token in found:
                at = _plain(word).index(token.text, at) + len(token.text)
                token.spaced = at in ends
            tokens += found
        self._tag(tokens)
        groups = _grouped(tokens)
        ahead = Ahead()
        for group in reversed(groups):
            ahead = self._say_group(group, ahead)
        for token in tokens_of(groups):
            if token.sound:
                token.sound = token.sound.replace("ɾ", "T").replace("ʔ", "t")
        return tokens_of(groups)

    def _tag(self, tokens: list[Token]) -> None:
        parts: list[str] = []
        owners: list[int] = []
        for index, token in enumerate(tokens):
            joined = _JOINED.match(token.text)
            for part in joined.groups() if joined else (token.text,):
                parts.append(part)
                owners.append(index)
        for index, tag in zip(reversed(owners), reversed(self._tagger.tag(parts)), strict=True):
            tokens[index].tag = tag  # of the first part, which is the word itself

    def _say_group(self, group: list[Token], ahead: Ahead) -> Ahead:
        if len(group) == 1:
            token = group[0]
            if token.sound is None:
                token.sound = self.dictionary.say(token.text, token.tag, ahead)
            if token.sound is None:
                token.sound = self._guess(token.text)
            return _ahead(ahead, token.sound, token.text, token.tag)
        # The longest part that is a word, then the longest of what is left.
        left, right = 0, len(group)
        while left < right:
            part = group[left:right]
            sound = None
            if all(token.sound is None for token in part):
                text = "".join(token.text for token in part)
                tag = max(part, key=lambda t: sum(1 + (c != c.lower()) for c in t.text)).tag
                sound = self.dictionary.say(text, tag, ahead)
            if sound is not None:
                part[0].sound = sound
                for token in part[1:]:
                    token.sound = ""
                ahead = _ahead(ahead, sound, text, tag)
                left, right = 0, left
            elif left + 1 < right:
                left += 1
            else:
                right -= 1
                token = group[right]
                if token.sound is None:
                    if all(c in _JUNK for c in token.text):
                        token.sound = ""
                    else:
                        group[0].sound = self._guess("".join(t.text for t in group))
                        for other in group[1:]:
                            other.sound = ""
                        return _ahead(ahead, group[0].sound, group[0].text, group[0].tag)
                left = 0
        _balance(group)
        return ahead

    def _guess(self, text: str) -> str:
        """Names that Americans know, and for the rest the letters."""
        said = []
        for part in re.findall(r"[A-Za-z'.-]+", text):
            if stripped := part.strip("'-."):
                said.append(self._name(stripped))
        return " ".join(said)

    def _name(self, word: str) -> str:
        lower = word.lower()
        if lower in self._names:
            return self._names[lower]
        if lower.endswith("'s") and lower[:-2] in self._names:
            stem = self._names[lower[:-2]]
            end = "s" if stem[-1] in "ptkfθ" else "ᵻz" if stem[-1] in "szʃʒʧʤ" else "z"
            return stem + end
        if "-" in word:
            return " ".join(self._name(part) for part in word.split("-") if part)
        return self._speller(word).replace("ɾ", "T").replace("ʔ", "t")


_FOLDED = str.maketrans(
    {"ø": "o", "Ø": "O", "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "’": "'", "‘": "'"}
)


def _plain(text: str) -> str:
    """Without accents, except in words that the dictionary has with them."""
    text = unicodedata.normalize("NFKD", text.translate(_FOLDED))
    return "".join(c for c in text if not unicodedata.combining(c))


def _grouped(tokens: list[Token]) -> list[list[Token]]:
    groups: list[list[Token]] = []
    joins = False
    for token in tokens:
        parts = [
            Token(text, token.tag, word=token.word) for text in _PARTS.findall(token.text)
        ] or [token]
        parts[-1].spaced = token.spaced
        for part in parts:
            if part.text in ("-", "–", "—") and not joins:
                part.sound = "—"
            elif not any(c.isalnum() for c in part.text) and part.text not in ("-", "'", "/"):
                part.sound = "".join(c for c in part.text if c in _PUNCTUATION)
            is_mark = part.sound is not None
            if groups and joins and not is_mark:
                groups[-1].append(part)
            else:
                groups.append([part])
            joins = not part.spaced and not is_mark
    return groups


def tokens_of(groups: list[list[Token]]) -> list[Token]:
    return [token for group in groups for token in group]


def _ahead(ahead: Ahead, sound: str | None, text: str, tag: str) -> Ahead:
    vowel = ahead.vowel
    for c in sound or "":
        if c in _PAUSES:
            vowel = None
            break
        if c in _VOWELS or c in _CONSONANTS:
            vowel = c in _VOWELS
            break
    return Ahead(vowel, text in ("to", "To") or (text == "TO" and tag in ("TO", "IN")))


def _balance(group: list[Token]) -> None:
    """Not every part of "ice-cream" has the full stress."""
    text = "".join(token.text for token in group)
    kinds = {c.isalpha() for c in text if c not in _JUNK}
    if "/" in text or len(kinds) > 1:
        for token in group[:-1]:
            token.spaced = True
        return
    said = [
        (PRIMARY in token.sound, _weight(token.sound), index)
        for index, token in enumerate(group)
        if token.sound
    ]

    def soften(index: int) -> None:
        group[index].sound = stressed(group[index].sound or "", -0.5)

    if len(said) == 2 and len(group[said[0][2]].text) == 1:
        soften(said[1][2])
    elif len(said) >= 2 and sum(loud for loud, _, _ in said) > (len(said) + 1) // 2:
        for _, _, index in sorted(said)[: len(said) // 2]:
            soften(index)
