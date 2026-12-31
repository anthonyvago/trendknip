"""Writing the stories: one question to the AI per video, and checking the answer.

A small model writes five stories that look alike when it is asked for five at once. So
every video has a question of its own, with another kind of story that the app picks, and
with what the other videos already used. The checks are rules; what they refuse goes back
to the AI with the reason.
"""

from __future__ import annotations

import random
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ..pipeline.captions import clean_text
from ..pipeline.texts import clean_hashtags, whole_phrase
from ..providers.base import LANGUAGES, BadAnswer, LLMProvider, load_prompt, without_tags
from . import shows, steps
from .model import DRAWN, MAX_SCENE_TEXT, MAX_SCENES, Creation, Plan, Scene, Story
from .understand import language_of
from .unsuitable import claims_truth, is_unsuitable

PROMPT_VERSION = "story_v1"
STEPS_PROMPT_VERSION = "story_steps_v1"

ATTEMPTS = 3
#: How long one picture stays when no look says it, in seconds.
SHOT_S = 3.5
MAX_TITLE = 60

#: How fast a voice reads a story, for the length to ask for.
WORDS_PER_S = 2.6
#: Of the number of words that was asked. A small model counts badly. What is left of the
#: difference is put right with the speed of the voice, or by asking again.
SHORTEST, LONGEST = 0.7, 1.4
MIN_SCENES = 3
#: The first sentence has to be over before people swipe.
MAX_OPENING_WORDS = 18
#: Share of the telling words of a story that is also in another one.
MAX_ALIKE = 0.45

#: The app picks, because a model left alone picks the same one every time.
KINDS = (
    "somebody whom everyone underestimates turns out to be the only one who can solve it",
    "a mystery with one clue that everybody overlooks",
    "a small kind act that comes back later in a way nobody expects",
    "a mistake that turns out to be the best thing that could happen",
    "a rule that nobody may break, and somebody does",
    "two rivals who need each other",
    "something that everybody takes for worthless, and is not",
    "a promise that becomes harder and harder to keep",
    "a joke that gets out of hand",
    "a place where something is different every time you come back",
    "somebody who is not who they say they are, with a good reason",
    "a race against time in which the slowest one wins",
)

#: Then there is no story to tell in steps.
_FACTS = re.compile(
    r"\b(?:facts?|tips?|explain\w*|explanation|how to|feit(?:en|jes)?|weetjes|uitleg\w*|"
    r"leg uit|hoe je)\b",
    re.IGNORECASE,
)

_STRING = {"type": "string"}
_SCENE = {
    "type": "object",
    "properties": {"text": _STRING, "shows": shows.SCHEMA, "picture": _STRING},
    "required": ["text", "shows", "picture"],
    "additionalProperties": False,
}
#: In this order, so the model has decided on the ending before it writes the scenes.
_FIELDS: dict[str, Any] = {
    "hero": _STRING,
    "place": _STRING,
    "ending": _STRING,
    "title": _STRING,
    "scenes": {"type": "array", "items": _SCENE},
    "description": _STRING,
    "hashtags": {"type": "array", "items": _STRING},
}
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": _FIELDS,
    "required": list(_FIELDS),
    "additionalProperties": False,
}


class Refused(ValueError):
    """The app does not take this story. The message goes to the AI, so without quotes."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Order:
    """What one video has to be."""

    prompt: str
    plan: Plan
    kind: str
    others: Sequence[Story] = ()
    #: What the user wants to be different.
    wish: str = ""
    #: Tone and names from the look and the characters of the user.
    tone: str = ""
    names: Sequence[str] = ()
    #: How long one picture stays, from the look.
    shot_s: float | None = None
    #: More or fewer words than the length asks for, when the voice turned out to be
    #: faster or slower.
    stretch: float = 1.0
    #: A source of pictures that goes by the free words was chosen.
    describes: bool = False
    #: Of this video, for what the app picks.
    seed: str = ""

    @property
    def words(self) -> int:
        return round(self.plan.seconds * WORDS_PER_S * self.stretch)

    @property
    def scenes(self) -> int:
        # A scene has at least one sentence, so it cannot follow a pace that is very fast.
        shot_s = min(8.0, max(2.5, self.shot_s or SHOT_S))
        return max(4, min(MAX_SCENES - 2, round(self.plan.seconds / shot_s)))


def order_for(creation: Creation, position: int, *, wish: str = "", stretch: float = 1.0) -> Order:
    options = creation.options
    return Order(
        prompt=creation.prompt,
        plan=creation.plan,
        kind=kind_for(creation.id, position),
        others=[v.story for v in creation.videos if v.story and v.position != position],
        wish=wish,
        tone=(options.look.tone if options.look else None) or creation.plan.tone,
        names=[character.name for character in options.characters if character.name],
        shot_s=options.look.shot_s if options.look else None,
        seed=f"{creation.id} {position}",
        describes=bool(set(options.pictures) - {DRAWN, "own"}),
        stretch=stretch,
    )


def kind_for(seed: str, position: int) -> str:
    """Another kind of story for every video, and others for another creation."""
    kinds = list(KINDS)
    random.Random(seed).shuffle(kinds)  # noqa: S311 - variety, not a secret
    return kinds[(position - 1) % len(kinds)]


async def write(provider: LLMProvider, order: Order) -> Story:
    """Ask for one story, at most three times.

    Raises :class:`Refused` when none of them can be used, or the error of the provider.
    """
    by_steps = provider.name == "ollama" and not _FACTS.search(order.prompt)
    system = load_prompt(STEPS_PROMPT_VERSION if by_steps else PROMPT_VERSION)
    question = question_for(order, by_steps=by_steps)
    schema = steps.schema_for(order.scenes, order.words) if by_steps else SCHEMA
    refused: Refused | None = None
    for _ in range(ATTEMPTS):
        again = question
        if refused:
            again += f"\n\nYour last story could not be used: {refused}. Write a new one."
        story = await provider.ask(system, again, schema, _read_steps if by_steps else read)
        try:
            check(story, order)
        except Refused as reason:
            refused = reason
        else:
            if by_steps and order.describes:
                await _describe(provider, story)
            return story
    assert refused
    raise refused


async def _describe(provider: LLMProvider, story: Story) -> None:
    """What is to be seen in each scene. In steps the story comes without it."""
    question, schema = steps.pictures_for([scene.text for scene in story.scenes], story.place)
    try:
        wishes = await provider.ask(steps.PICTURES, question, schema, steps.read_pictures)
    except BadAnswer:
        return  # the place is already there
    for scene, wish in zip(story.scenes, wishes, strict=False):
        scene.wish = _line(wish, 200) or scene.wish


def _read_steps(answer: Any) -> Story:
    return read(steps.as_answer(answer))


def question_for(order: Order, *, by_steps: bool = False) -> str:
    language = LANGUAGES[order.plan.language]
    parts = [f"<request>\n{without_tags(order.prompt)}\n</request>"]
    if order.plan.count > 1:
        parts.append("Write only one of the videos.")
    parts.append(f"If the request leaves the story to you, make it this kind: {order.kind}.")
    if by_steps:
        parts.append(
            steps.question_for(order.scenes, order.words, order.plan.language, seed=order.seed)
        )
    else:
        parts.append(f"Write {order.scenes} scenes, together about {order.words} words.")
    if order.tone:
        parts.append(f"The tone is {order.tone}.")
    if names := without_tags(", ".join(order.names)):
        parts.append(f"The main character and the others are called: {names}.")
    if wish := without_tags(order.wish).strip():
        parts.append(f"<wish>\n{wish}\n</wish>")
    if order.others:
        used = "\n".join(f"- {s.hero}; {s.place}; {s.ending}" for s in order.others)
        parts.append(
            "The other videos already use this. Choose another main character, another "
            f"place, and another ending:\n{without_tags(used)}"
        )
    # A small model forgets this when it is only in the instructions.
    english = "place" if by_steps else "picture"
    parts.append(f'Write everything in {language}, and only "{english}" in English.')
    return "\n\n".join(parts)


# --------------------------------------------------------------------------
# Reading the answer
# --------------------------------------------------------------------------

_STAGE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\*+|_{2,}")
_SPEAKER = re.compile(
    r"^(?:narrator|voice(?:-?over)?|verteller|sc[eè]ne \d+)\s*:\s*", re.IGNORECASE
)
_EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f\u200d]")
#: A last sentence that asks the viewer something or gives a lesson.
_AFTER_THE_END = re.compile(
    r"\b(?:follow (?:me|us|for)|subscribe|like and|comment below|let (?:me|us) know|"
    r"what would you|would you have|to be continued|part (?:2|two)|the (?:moral|lesson)|"
    r"volg (?:me|mij|ons)|abonneer|laat het (?:me|ons) weten|reageer hieronder|wat zou jij|"
    r"zou jij|wordt vervolgd|deel (?:2|twee)|de (?:moraal|les))\b",
    re.IGNORECASE,
)
#: Where a model goes on with a second answer inside a text.
_AFTER_ANSWER = re.compile(r"[{}`]|”\s*,\s*“\w+”\s*:")
_LOOSE_END = re.compile(r"([.!?…](?:[\"”](?=[\s.,;:])|(?=[\s,;:])))[\s.,;:\"”]+$")
_ENDS = ".!?…\"'”’"


def read(answer: Any) -> Story:
    """Make a story of the answer, and repair what can be repaired."""
    given = answer.get("scenes") if isinstance(answer, dict) else None
    if not isinstance(given, list):
        raise BadAnswer('there is no list "scenes" in it')
    scenes: list[Scene] = []
    for item in given:
        text = _tidy(spoken(item.get("text"))) if isinstance(item, dict) else ""
        if text:
            wish, seen = _line(item.get("picture"), 300), shows.read(item.get("shows"))
            scenes += [Scene(text=part, wish=wish, shows=seen) for part in _parts(text)]
    while len(scenes) > MIN_SCENES and _AFTER_THE_END.search(scenes[-1].text):
        scenes.pop()
    if not scenes:
        raise BadAnswer("no scene has a text")
    hashtags = answer.get("hashtags")
    if isinstance(hashtags, str):
        hashtags = hashtags.split(",")
    words = [h for h in hashtags if isinstance(h, str)] if isinstance(hashtags, list) else []
    return Story(
        title=whole_phrase(_line(answer.get("title"), 200), MAX_TITLE) or "",
        description=_tidy(_line(answer.get("description"), 500)),
        hashtags=[h for h in clean_hashtags(words) if not _STYLE.search(h)],
        hero=_line(answer.get("hero"), 200),
        place=_line(answer.get("place"), 200),
        ending=_line(answer.get("ending"), 300),
        scenes=scenes[:MAX_SCENES],
    )


def _line(value: Any, limit: int) -> str:
    if isinstance(value, str):
        value = _AFTER_ANSWER.split(value, 1)[0]
    return clean_text(without_tags(value))[:limit].strip() if isinstance(value, str) else ""


def spoken(value: Any) -> str:
    """Only what a voice can say."""
    text = _EMOJI.sub("", _STAGE.sub(" ", _line(value, 8000)))
    text = " ".join(_SPEAKER.sub("", text.strip()).split())
    return text if not text or text[-1] in _ENDS else f"{text}."


def _tidy(text: str) -> str:
    """A model that has to stop writes things such as ``forever.”,.``"""
    text = _LOOSE_END.sub(r"\1", text)
    if len(re.findall('["”“]', text)) % 2:
        text = text.rstrip('"”“')
    return text


def _parts(text: str) -> list[str]:
    """A scene that is too long becomes several, at the ends of sentences."""
    parts: list[str] = []
    for sentence in sentences_of(text):
        if parts and len(parts[-1]) + len(sentence) < MAX_SCENE_TEXT:
            parts[-1] = f"{parts[-1]} {sentence}"
        else:
            parts += _pieces(sentence)
    return parts


def _pieces(sentence: str) -> list[str]:
    pieces = [""]
    for word in sentence.split():
        if len(pieces[-1]) + len(word) >= MAX_SCENE_TEXT:
            pieces.append("")
        pieces[-1] = f"{pieces[-1]} {word[: MAX_SCENE_TEXT - 1]}".strip()
    return [piece for piece in pieces if piece]


def sentences_of(text: str) -> list[str]:
    """Punctuation and quotation marks stay with their sentence."""
    return re.findall(r"\S(?:.*?[.!?…]+[\"'”’)]*(?=\s|$)|.*$)", text)


#: Sentences that belong together in one scene of a text of the user.
_SCENE_WORDS = 16


def from_text(text: str) -> Story:
    """A story that the user wrote. It is used as it is, cut into scenes."""
    scenes: list[str] = []
    for line in text.splitlines():
        for number, sentence in enumerate(sentences_of(spoken(line))):
            if number and len(f"{scenes[-1]} {sentence}".split()) <= _SCENE_WORDS:
                scenes[-1] = f"{scenes[-1]} {sentence}"
            else:
                scenes += _pieces(sentence)
    if not scenes:
        raise Refused("story_unusable", "there is no text in it")
    # A long text has more scenes than fit, so neighbours share a picture.
    while len(scenes) > MAX_SCENES:
        at = min(range(len(scenes) - 1), key=lambda i: len(scenes[i]) + len(scenes[i + 1]))
        if len(scenes[at]) + len(scenes[at + 1]) >= MAX_SCENE_TEXT:
            raise Refused("story_too_long", "the text is too long for one video")
        scenes[at : at + 2] = [f"{scenes[at]} {scenes[at + 1]}"]
    first = sentences_of(scenes[0])[0]
    return Story(
        title=whole_phrase(first, MAX_TITLE) or first[:MAX_TITLE],
        own=True,
        scenes=[Scene(text=scene) for scene in scenes],
    )


# --------------------------------------------------------------------------
# Checking it
# --------------------------------------------------------------------------

_STYLE = re.compile(r"\bvira(?:l|le|al)\b", re.IGNORECASE)


def check(story: Story, order: Order) -> None:
    """Raise :class:`Refused` with the first thing that is wrong."""
    everything = " ".join((story.title, story.description, story.text))
    if is_unsuitable(everything):
        raise Refused("story_unsuitable", "it is not suitable for children")
    if claims_truth(everything):
        raise Refused("story_unusable", "it says that it is a true story")
    if _STYLE.search(everything):
        raise Refused("story_unusable", "it talks about going viral, which is only the style")
    words = len(story.text.split())
    if words < SHORTEST * order.words or len(story.scenes) < MIN_SCENES:
        raise Refused("story_unusable", f"it is too short, with {words} words")
    if words > LONGEST * order.words:
        raise Refused("story_unusable", f"it is too long, with {words} words")
    if len(sentences_of(story.scenes[0].text)[0].split()) > MAX_OPENING_WORDS:
        raise Refused("story_unusable", "the first sentence is too long")
    said = [_plain(sentence) for scene in story.scenes for sentence in sentences_of(scene.text)]
    if len(set(said)) < len(said) - 1:
        raise Refused("story_unusable", "it repeats sentences")
    if language_of(story.text) not in (order.plan.language, None):
        language = LANGUAGES[order.plan.language]
        raise Refused("story_unusable", f"it is not in {language}")
    if not story.title:
        raise Refused("story_unusable", "it has no title")
    for other in order.others:
        if reason := alike(story, other, names=order.names):
            raise Refused("story_too_alike", f"another video already has {reason}")


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _name(hero: str) -> str:
    """The first word with a capital, which is the name in "Lina, a shy builder"."""
    words = re.findall(r"[^\W\d_]+", hero)
    return next((word.lower() for word in words if word[0].isupper() and len(word) > 2), "")


def _telling(text: str) -> set[str]:
    """The words that say what a story is about: the longer ones."""
    return {word[:7] for word in re.findall(r"[^\W\d_]+", text.lower()) if len(word) > 4}


def alike(story: Story, other: Story, *, names: Sequence[str] = ()) -> str | None:
    """What two stories share, in words for the AI. None when they differ enough."""
    name = _name(story.hero)
    chosen = {_name(name) for name in names}  # by the user, for all videos
    if name and name == _name(other.hero) and name not in chosen:
        return "a main character with that name"
    if _plain(story.title) == _plain(other.title):
        return "that title"
    if _share(_telling(story.ending), _telling(other.ending), least=3) > 0.6:
        return "that ending"
    if _share(_telling(story.text), _telling(other.text)) > MAX_ALIKE:
        return "nearly the same story"
    return None


def _share(a: set[str], b: set[str], *, least: int = 4) -> float:
    smallest = min(len(a), len(b))
    return len(a & b) / smallest if smallest >= least else 0.0
