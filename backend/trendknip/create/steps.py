"""Asking a small model for a story.

A model that runs on a laptop loses the thread in a long answer: it writes half of the words,
repeats itself, and picks things to draw that do not belong to the sentence. So here it first
decides who, what, and the surprise, and then fills in one part of the story at a time. The
answer cannot be too short, because the schema says how long each part is. What is drawn
follows from the sentences.
"""

from __future__ import annotations

import random
from typing import Any

from ..providers.base import BadAnswer

#: The parts of a story in order, with what belongs in them.
_PARTS = {
    "opening": "the hero, by name, sees or does something that should be impossible or forbidden",
    "goal": "what the hero wants, and why it matters today",
    "problem": "what stands in the way",
    "attempt": "what the hero tries, and how it goes wrong",
    "worse": "how it gets worse, with something that somebody else says or does",
    "clue": "something small that the hero notices and everybody else missed",
    "choice": "what the hero does now, although it is difficult",
    "surprise": "the secret comes out: who or what was behind the opening",
    "ending": "what the hero does with the secret, and what changes for good. "
    "This is the last sentence, so the story is over",
}
#: Which parts a short story has. The first are the most needed.
_NEEDED = (
    *("opening", "problem", "surprise", "ending", "attempt", "clue"),
    *("worse", "goal", "choice"),
)
#: What the model decides on before it writes.
_PLAN = {
    "hero": "a first name and one trait",
    "place": "where it happens, in English, in at most five words",
    "secret": "what nobody knows yet and only comes out at the end",
}
#: What the app draws well, so the picture shows what is said. Every video gets a few of
#: them to choose from, which also keeps the stories apart.
_PLACES = (
    *("an obstacle course", "a tall tower", "a small town", "a bedroom", "a school corridor"),
    *("a city street", "a forest", "a green hill", "a beach", "a planet in space"),
)
_THINGS = (
    *("a door", "a sign", "a chest", "a key", "coins", "a trophy", "a phone", "a letter"),
    *("a gift", "a button", "a lamp", "a portal", "a clock", "a crown", "a wall", "a fire"),
)
_OFFERED = 3

_AFTER = {
    "title": "at most 50 characters. It makes curious and does not give away the secret",
    "description": "one sentence about the video",
}

_CHARACTERS_PER_WORD = 5.5

_EXAMPLE = {
    "en": """\
"hero": "Noor, stubborn", "place": "a school at night",
"secret": "the clock was calling for its maker",
"opening": "Every night at nine, the broken clock called out for Noor.",
"problem": "The caretaker heard nothing and wanted to throw it away in the morning.",
"attempt": "Noor hid it under her coat, but it only shouted louder.",
"surprise": "On the back she found her own name, in the handwriting of her grandfather.",
"ending": "She wound it up one last time, and it softly said: good night, Noor." """,
    "nl": """\
"hero": "Noor, koppig", "place": "a school at night",
"secret": "de klok riep de kleindochter van zijn maker",
"opening": "Elke avond om negen uur riep de kapotte klok om Noor.",
"problem": "De conciërge hoorde niets en wilde hem morgen weggooien.",
"attempt": "Noor verstopte hem onder haar jas, maar hij riep alleen maar harder.",
"surprise": "Op de achterkant vond ze haar eigen naam, in het handschrift van haar opa.",
"ending": "Ze wond hem nog één keer op, en hij zei zacht: slaap lekker, Noor." """,
}


def parts_for(scenes: int) -> list[str]:
    chosen = _NEEDED[: max(4, min(len(_NEEDED), scenes))]
    return [name for name in _PARTS if name in chosen]


def _some(words: tuple[str, ...], seed: str) -> str:
    chosen = random.Random(seed).sample(words, _OFFERED)  # noqa: S311 - variety, not a secret
    return ", ".join(chosen)


def question_for(scenes: int, words: int, language: str, *, seed: str) -> str:
    """What comes after the request."""
    parts = parts_for(scenes)
    each = round(words / len(parts))
    fields = _PLAN | {name: _PARTS[name] for name in parts} | _AFTER
    listed = "\n".join(f'- "{name}": {what}' for name, what in fields.items())
    return (
        f"Fill in these fields:\n{listed}\n\n"
        f'Read one after another, "{parts[0]}" to "ending" are the story that the voice says. '
        f"So every part goes on where the one before stopped, and has about {each} words. "
        f"Unless the request says where, it happens in one of these: {_some(_PLACES, seed)}. "
        f"One or two of these things matter in it, and you name them: {_some(_THINGS, seed)}.\n\n"
        "This example is about something else and shorter. Use nothing of it, only see how "
        f"every sentence makes something happen:\n{_EXAMPLE[language]}"
    )


def schema_for(scenes: int, words: int) -> dict[str, Any]:
    parts = parts_for(scenes)
    usual = words / len(parts) * _CHARACTERS_PER_WORD
    fields: dict[str, Any] = {name: {"type": "string", "maxLength": 120} for name in _PLAN}
    for name in parts:
        # Somebody has to have heard the first sentence before they swipe.
        length = min(usual, 60) if name == "opening" else usual
        fields[name] = {
            "type": "string",
            "minLength": round(length * 0.75),
            "maxLength": round(length * 2),
        }
    fields |= {name: {"type": "string", "maxLength": 160} for name in _AFTER}
    fields["hashtags"] = {"type": "array", "items": {"type": "string"}, "maxItems": 3}
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def as_answer(given: Any) -> Any:
    """In the form that ``stories.read`` knows."""
    if not isinstance(given, dict):
        return given
    place = given.get("place")
    texts = [given[name] for name in _PARTS if isinstance(given.get(name), str)]
    return {
        **{name: given.get(name) for name in ("hero", "place", "title", "description")},
        "ending": given.get("secret"),
        "hashtags": given.get("hashtags"),
        "scenes": [{"text": text, "picture": place} for text in texts],
    }


#: For sources that go by free words, such as stock videos and AI pictures.
PICTURES = (
    "You say what a viewer sees while a story is read out. Answer with JSON only. Write in "
    "English, at most ten words per picture: who does what, with which thing, and where. "
    "No text in the picture, no brands, and no real people."
)


def pictures_for(texts: list[str], place: str) -> tuple[str, dict[str, Any]]:
    listed = "\n".join(f"{number}. {text}" for number, text in enumerate(texts, 1))
    fields = {str(n): {"type": "string", "maxLength": 100} for n in range(1, len(texts) + 1)}
    schema = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }
    return f"The place: {place}\n{listed}\n\nGive the picture of every number.", schema


def read_pictures(given: Any) -> list[Any]:
    if not isinstance(given, dict):
        raise BadAnswer("it is not an object")
    return [given.get(str(number)) for number in range(1, len(given) + 1)]
