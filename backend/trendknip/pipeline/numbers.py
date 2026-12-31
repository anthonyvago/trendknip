"""The numbers in a text, in figures or in Dutch or English words.

Used to notice that a title names a number nobody said.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

_ENGLISH = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
)
_DUTCH = (
    "nul een twee drie vier vijf zes zeven acht negen tien elf twaalf dertien veertien vijftien "
    "zestien zeventien achttien negentien"
)
_ENGLISH_TENS = "twenty thirty forty fifty sixty seventy eighty ninety"
_DUTCH_TENS = "twintig dertig veertig vijftig zestig zeventig tachtig negentig"

_SMALL = {
    word: value for names in (_ENGLISH, _DUTCH) for value, word in enumerate(names.split())
} | {
    word: 10 * value
    for names in (_ENGLISH_TENS, _DUTCH_TENS)
    for value, word in enumerate(names.split(), start=2)
}
_SMALL["één"] = 1
_SCALES = {
    **{"hundred": 100, "honderd": 100, "thousand": 1000, "duizend": 1000},
    **{"million": 10**6, "miljoen": 10**6, "billion": 10**9, "miljard": 10**9},
}

#: The words a Dutch number is glued together from, the longest first.
_PARTS = re.compile(
    "|".join(sorted({*_SMALL, *_SCALES, "en", "ën"} - {"zero"}, key=len, reverse=True))
)
_FIGURE = re.compile(r"\d+(?:[.,]\d+)*")
_THOUSANDS = re.compile(r"\d{1,3}(?:[.,]\d{3})+")


def numbers_in(text: str) -> set[float]:
    """Every number, and the numbers it is made of: "250" for "two hundred and fifty"."""
    found = {_value(figure) for figure in _FIGURE.findall(text)}
    run: list[int] = []
    for word in [*re.findall(r"[^\W\d_]+", text.lower()), ""]:
        parts = _parts(word)
        if parts:
            found |= {float(part) for part in parts} | {float(_total(parts))}
            run += parts
        elif word != "and":
            if run:
                found.add(float(_total(run)))
            run = []
    return found


def _value(figure: str) -> float:
    if _THOUSANDS.fullmatch(figure):
        return float(re.sub(r"[.,]", "", figure))
    try:
        return float(figure.replace(",", "."))
    except ValueError:  # such as 12.30.45
        return float(re.sub(r"[.,]", "", figure))


def _parts(word: str) -> list[int]:
    """The numbers in a word: [4, 50] for "vierenvijftig". Empty for another word."""
    pieces = [match.group() for match in _PARTS.finditer(word)]
    if "".join(pieces) != word or word in {"en", "ën"}:
        return []
    return [_SMALL[p] if p in _SMALL else _SCALES[p] for p in pieces if p not in {"en", "ën"}]


def _total(parts: list[int]) -> int:
    total = current = 0
    for part in parts:
        if part == 100:
            current = max(current, 1) * 100
        elif part > 100 and part in _SCALES.values():
            total += max(current, 1) * part
            current = 0
        else:
            current += part
    return total + current


def invented(text: str, said: set[float]) -> Iterator[float]:
    """The numbers in a text that were not said. "One" is mostly no number."""
    return (number for number in numbers_in(text) if number not in said and number != 1)
