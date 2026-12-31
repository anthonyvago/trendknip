"""Asking a small model for a story.

A model that runs on a laptop loses the thread in a long answer: it writes half of the words,
repeats itself, and picks things to draw that do not belong to the sentence. It also has no
plot of its own. So the app brings the plot (``plots.py``), or takes that of the user, and the
model fills in one part of the story at a time. The answer cannot be too short, because the
schema says how long each part is. What is drawn follows from the sentences.
"""

from __future__ import annotations

import re
from typing import Any

from ..providers.base import BadAnswer
from .plots import GAME_WORDS, PARTS, Cast, Plot, parts_for

#: What belongs in each part when the user says what happens.
_ASKED = {
    "opening": "{hero} sees or does something that should be impossible or forbidden",
    "goal": "what {hero} wants, and why it matters today",
    "problem": "what stands in the way",
    "clue": "something small that everybody else misses",
    "attempt": "what {hero} tries, and how it goes wrong",
    "worse": "how it gets worse, with something that somebody else says or does",
    "turn": "the small thing turns out to be what it is all about",
    "ending": "what changes for good. It answers the opening, and the story is over",
}
_AFTER = {
    "title": "at most 50 characters. It makes curious and does not give away the end",
    "description": "one sentence about the video",
}
_CHARACTERS_PER_WORD = 5.5


def question_for(
    scenes: int, words: int, *, plot: Plot | None, cast: Cast, language: str, game: bool
) -> str:
    """What comes after the request."""
    parts = parts_for(scenes)
    each = round(words / len(parts))
    lines = plot.lines if plot else _ASKED
    told = "\n".join(f'"{name}": {cast.fill(lines[name])}' for name in parts)
    if plot is None:
        task = "Tell what the request says, in these parts:"
        rules = [f"The main character is called {cast.hero}, unless the request says it."]
    elif plot.is_true:
        task = "Follow these steps, about the subject of the request:"
        rules = ["Only use what you are sure of. Give no number or name that you doubt."]
    else:
        task = "Retell this plot in the world of the request:"
        rules = [
            "The same happens in every part, in the same order, with the same end.",
            f"Keep the names, and keep the {plot.clue}: it comes back at the end.",
            "Change where it happens and what it looks like, so it fits the request.",
        ]
    if game and not (plot and plot.is_true):
        rules.append(f"It happens inside the game. Use words such as {', '.join(GAME_WORDS[:9])}.")
    rules += [
        f"Every part is one or two short sentences, together about {each} words. The story "
        "has to be clear for somebody who only hears these parts.",
        "Bring in nothing that has no use later.",
    ]
    rules += [f'Then "{name}": {what}.' for name, what in _AFTER.items()]
    rules.append(f"All of it is in {language}.")
    return f"{task}\n{told}\n\n" + "\n".join(f"- {rule}" for rule in rules)


def schema_for(scenes: int, words: int) -> dict[str, Any]:
    parts = parts_for(scenes)
    usual = words / len(parts) * _CHARACTERS_PER_WORD
    # In at most five words, in English, for the pictures.
    fields: dict[str, Any] = {"place": {"type": "string", "maxLength": 50}}
    for name in parts:
        fields[name] = {
            "type": "string",
            "minLength": round(usual * 0.7),
            "maxLength": round(usual * 2),
        }
    fields |= {name: {"type": "string", "maxLength": 160} for name in _AFTER}
    fields["hashtags"] = {"type": "array", "items": {"type": "string"}, "maxItems": 3}
    return _object(fields)


def _object(fields: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def as_answer(given: Any, cast: Cast) -> Any:
    """In the form that ``stories.read`` knows."""
    if not isinstance(given, dict):
        return given
    place = given.get("place")
    texts = [given[name] for name in PARTS if isinstance(given.get(name), str)]
    return {
        **{name: given.get(name) for name in ("place", "title", "description", "hashtags")},
        "hero": cast.hero,
        "ending": given.get("ending"),
        "scenes": [{"text": text, "picture": place} for text in texts],
    }


# --------------------------------------------------------------------------
# Is it still the story that was asked?
# --------------------------------------------------------------------------

#: "He finds a single blue feather", and then nothing happens with it.
_NEW_THING = re.compile(
    r"\b(?:a|an|een)\s+(?:single|small|tiny|strange|enkele?|kleine?|vreemde?)\W+"
    r"(\w+)(?:\W+(\w{4,}))?",
    re.IGNORECASE,
)
_BROKEN = re.compile(r"[,;:.][\"”]?[,;:]|[\"”“][,.;:]{2}|\s[,.;:!?]|(?<!\.)\.\.(?!\.)|[<>{}|\\]")


def faults(texts: list[str], plot: Plot | None, *, game: bool, english: bool) -> str | None:
    """Why it does not hold together, in words for the AI. Rules, so they can be wrong: the
    app takes the last story anyway when only this is left."""
    whole, end = " ".join(texts).lower(), " ".join(texts[-2:]).lower()
    if any(_BROKEN.search(text) for text in texts):
        return "the punctuation is broken"
    if plot and not plot.is_true and english:
        if not _same(plot.clue, " ".join(texts[:-2])):
            return f"the {plot.clue} is missing before the end"
        if not _same(plot.clue, end):
            return f"the {plot.clue} does not come back at the end"
    if game and not (plot and plot.is_true):
        words = set(re.findall(r"\w+", whole))
        if sum(any(_stem(w) == _stem(g) for w in words) for g in GAME_WORDS) < _WORLD_WORDS:
            return "it could happen anywhere, and has to happen in the game"
    for text in texts[1:-2]:
        for found in _NEW_THING.findall(text):
            # "Blue feather", but also "boat turned": one of the two is the thing.
            things = [word for word in found if len(word) >= _THING_LETTERS]
            if things and not any(whole.count(_stem(thing)) > 1 for thing in things):
                return f"nothing is done with the {' '.join(things)}"
    return None


_WORLD_WORDS = 2
_THING_LETTERS = 4


def _stem(word: str) -> str:
    return word.lower()[: max(4, len(word) - 2)]


def _same(word: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(_stem(word))}", text, re.IGNORECASE) is not None


#: For sources that go by free words, such as stock videos and AI pictures.
PICTURES = (
    "You say what a viewer sees while a story is read out. Answer with JSON only. Write in "
    "English, at most ten words per picture: who does what, with which thing, and where. "
    "No text in the picture, no brands, and no real people."
)


def pictures_for(texts: list[str], place: str) -> tuple[str, dict[str, Any]]:
    listed = "\n".join(f"{number}. {text}" for number, text in enumerate(texts, 1))
    fields = {str(n): {"type": "string", "maxLength": 100} for n in range(1, len(texts) + 1)}
    question = f"The place: {place}\n{listed}\n\nGive the picture of every number."
    return question, _object(fields)


def read_pictures(given: Any) -> list[Any]:
    if not isinstance(given, dict):
        raise BadAnswer("it is not an object")
    return [given.get(str(number)) for number in range(1, len(given) + 1)]
