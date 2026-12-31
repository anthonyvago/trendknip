"""What the app does not make (SPECIFICATION.md, 8.8), by rules in Dutch and English.

Word lists are crude: they miss things, and the question to the AI says the same in words.
Only words that hardly ever mean something innocent are here. "Kill" is not: a character in
a game can say it.
"""

from __future__ import annotations

import re

from ..pipeline.language import word_set

#: Whole words, or the start of a word with a *.
_WORDS = word_set(
    "sex sexy sexual* porn* nude* naked erotic* orgasm* fetish* rape* rapist* molest* "
    "incest* pedo* paedo* suicid* selfharm behead* decapitat* genocid* terrorist* cocaine "
    "heroin methamphet* nazi* hitler "
    "seks seksueel seksuele porno* naakt* erotisch* verkracht* aanrand* pedofiel* "
    "zelfmoord* zelfdoding* onthoofd* cocaïne heroïne"
)
_UNSUITABLE = re.compile(
    r"\b(?:"
    + "|".join(word.replace("*", r"\w*") for word in sorted(_WORDS))
    + r"|self[- ]harm|how to (?:make|build) (?:a )?(?:bomb|weapon)"
    r"|(?:bom|wapen) (?:maken|bouwen))\b",
    re.IGNORECASE,
)

_TRUE = re.compile(
    r"\b(?:true story|based on (?:a )?(?:true|real)|this really happened|"
    r"really happened to me|waargebeurd\w*|echt gebeurd)\b",
    re.IGNORECASE,
)


def is_unsuitable(text: str) -> bool:
    return _UNSUITABLE.search(text) is not None


def claims_truth(text: str) -> bool:
    return _TRUE.search(text) is not None
