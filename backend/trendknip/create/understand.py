"""What a prompt asks for, read by rules in Dutch and English.

Rules and no AI: the answer is there at once, is the same every time, and works for someone
without an AI. Only the subject needs understanding, and that goes to the AI as it is.
"""

from __future__ import annotations

import re

from ..pipeline.language import DUTCH, ENGLISH, word_set
from . import facts
from .model import (
    AD_SECONDS,
    DEFAULT_SECONDS,
    MAX_SECONDS,
    MAX_VIDEOS,
    MIN_SECONDS,
    Language,
    Plan,
    Tone,
)
from .style import style_of

_WORDS = (
    ("a", "an", "one", "een", "één"),
    ("two", "twee"),
    ("three", "drie"),
    ("four", "vier"),
    ("five", "vijf"),
    ("six", "zes"),
    ("seven", "zeven"),
    ("eight", "acht"),
    ("nine", "negen"),
    ("ten", "tien"),
)
_NUMBERS = {word: number for number, words in enumerate(_WORDS, start=1) for word in words}
_NUMBER = rf"(?P<number>\d{{1,4}}|{'|'.join(sorted(_NUMBERS, key=len, reverse=True))})"
_VIDEO = (
    r"(?:video['’]?s?|shorts?|clips?|filmpjes?|reels?|tiktoks?|films?|movies?|"
    r"story|stories|verhaal|verhalen|verhaaltjes?|episodes?|aflevering(?:en)?)"
)
#: "5 short funny videos", "vijf hele korte verticale video's".
_COUNT = re.compile(rf"\b{_NUMBER}\s+(?:[\w'’-]+\s+){{0,4}}?{_VIDEO}\b", re.IGNORECASE)
#: The same without "stories", which can also be what one video is about.
_VIDEO_ONLY = re.compile(
    rf"\b{_NUMBER}\s+(?:[\w'’-]+\s+){{0,4}}?"
    r"(?:video['’]?s?|shorts?|clips?|filmpjes?|reels?|tiktoks?|films?|movies?)\b",
    re.IGNORECASE,
)
#: Between a number and "video" these say that the number is of something else.
_OTHER_WORDS = word_set("of van for voor about over in with met and en")
_FEW = re.compile(
    r"\b(?:a few|some|several|a couple of|een paar|enkele|meerdere)\s+(?:[\w'’-]+\s+){0,3}?"
    r"(?:video['’]?s|shorts|clips|filmpjes|reels|tiktoks|stories|verhalen)\b",
    re.IGNORECASE,
)
#: How many "a few" is.
_SOME = 3

_SECONDS = re.compile(
    r"\b(?:(?P<low>\d{1,3})\s*(?:-|–|to|tot|à)\s*)?(?P<high>\d{1,3})[\s-]*"
    r"(?:s|secs?|seconds?|seconden?|tellen)\b",
    re.IGNORECASE,
)
_HALF_MINUTE = re.compile(
    r"\b(?:half a|half|een halve|halve)[\s-]+minu(?:te|ut(?:je)?)\b", re.IGNORECASE
)
_MINUTES = re.compile(
    rf"\b{_NUMBER}(?P<half>\s*(?:,5|\.5|and a half|en een half))?[\s-]*"
    r"(?:minutes?|minuten|minuut|min)\b",
    re.IGNORECASE,
)

_LANGUAGE: tuple[tuple[re.Pattern[str], Language], ...] = (
    (re.compile(r"\b(?:dutch|nederlands|nederlandse|nederlandstalige?)\b", re.IGNORECASE), "nl"),
    (re.compile(r"\b(?:english|engels|engelse|engelstalige?)\b", re.IGNORECASE), "en"),
)

#: What comes before the subject.
_ABOUT = re.compile(
    r"\b(?:based on|inspired by|about|on the (?:topic|subject) of|"
    r"gebaseerd op|op basis van|geïnspireerd op|over|rond)\s+",
    re.IGNORECASE,
)
#: A sentence that is only about the form.
_FORM_ONLY = re.compile(
    r"^(?:they|all|every|each|the|ze|alle|allemaal|elke?|iedere?|de|het)\b.{0,60}"
    r"\b(?:different|unique|verschillende?|anders|andere|unieke?|"
    r"seconds?|seconden|minutes?|minuten|minuut|english|dutch|engels|nederlands)\b.{0,30}$",
    re.IGNORECASE,
)
#: Where the video goes says nothing about what it is about.
_FOR_WHERE = re.compile(
    r"\s*\b(?:to (?:post|upload|put|share) on|for|on|voor|op)\s+(?:my |mijn )?"
    r"(?:youtube(?: shorts?)?|shorts|tiktok|instagram(?: reels)?|reels|facebook)\b",
    re.IGNORECASE,
)
#: "Can you make me", "I want to have", "maak voor mij": one word after another.
_COMMAND = re.compile(
    r"^(?:(?:uhm?|ehm?|so|please|can|could|kun|kan|you|je|i|ik|we|want|need|would|like|love|wil|"
    r"zou|graag|to|have|hebben|generate|make|create|write|give|do|maak|genereer|schrijf|geef|"
    r"bedenk|doe|maar|me|us|mij|ons|eens|an?|een|just)\b[\s,]*)+",
    re.IGNORECASE,
)


_TONES: tuple[tuple[re.Pattern[str], Tone], ...] = (
    (
        re.compile(r"\b(?:funny|humorous|hilarious|grappige?|humoristische?|lollige?)\b", re.I),
        "funny",
    ),
    (re.compile(r"\b(?:scary|creepy|spooky|horror|enge?|griezelige?)\b", re.I), "scary"),
    (re.compile(r"\b(?:exciting|thrilling|spannende?)\b", re.I), "exciting"),
    (
        re.compile(r"\b(?:sad|emotional|verdrietige?|zielige?|emotionele?|ontroerende?)\b", re.I),
        "sad",
    ),
    (re.compile(r"\b(?:calm|relaxing|soothing|rustige?|ontspannende?)\b", re.I), "calm"),
)
#: A story that the user gives, after a colon or on the next lines.
_GIVEN = re.compile(
    r"\b(?:this|the following|my(?: own)?|deze|dit|het volgende|mijn(?: eigen)?)\s+"
    r"(?:story|text|script|verhaal|verhaaltje|tekst)\b[^:\n.!?]{0,40}(?::|\n)\s*(?P<text>\S.*)",
    re.IGNORECASE | re.DOTALL,
)
#: Shorter than this it is the idea of a story, which still has to be written.
_GIVEN_WORDS = 25


def understand(prompt: str) -> Plan:
    given = _GIVEN.search(prompt)
    story = given["text"].strip() if given else ""
    if given is None or len(story.split()) < _GIVEN_WORDS:
        return _understand(prompt)
    # What is in the text is not a wish about the video.
    plan = _understand(prompt[: given.start("text")])
    if "language" not in plan.said:
        plan.language = language_of(story) or plan.language
    plan.story, plan.count = story, 1
    return plan


def _understand(prompt: str) -> Plan:
    prompt = " ".join(prompt.split())
    count, seconds = _count(prompt), _seconds(prompt)
    named = any(pattern.search(prompt) for pattern, _ in _LANGUAGE)
    plan = Plan(
        subject=_subject(prompt),
        seconds=max(MIN_SECONDS, min(MAX_SECONDS, seconds or DEFAULT_SECONDS)),
        language=_language(prompt),
        tone=next((tone for pattern, tone in _TONES if pattern.search(prompt)), ""),
    )
    plan.kind = facts.kind_of(prompt)
    if plan.kind != "story":
        plan.facts = facts.read(prompt, language_of(prompt) or plan.language)
        if seconds is None:
            plan.seconds = AD_SECONDS
    plan.style = style_of(prompt, plan.kind)
    if count is not None:
        plan.count = max(1, min(MAX_VIDEOS, count))
        plan.said.append("count")
    if seconds is not None:
        plan.said.append("seconds")
    if named:
        plan.said.append("language")
    return plan


def _value(text: str) -> int:
    return int(text) if text.isdigit() else _NUMBERS[text.lower()]


def _count(prompt: str) -> int | None:
    # Without the lengths, or "a 30 second video" would be thirty videos.
    prompt = _HALF_MINUTE.sub(" ", _SECONDS.sub(" ", _MINUTES.sub(" ", prompt)))
    if _FEW.search(prompt):
        return _SOME
    # "One video with three stories" is one video.
    for pattern in (_VIDEO_ONLY, _COUNT):
        for match in pattern.finditer(prompt):
            if not _OTHER_WORDS & set(match.group().lower().split()):
                return _value(match["number"])
    return None


def _seconds(prompt: str) -> int | None:
    minutes = _MINUTES.search(prompt)
    if _HALF_MINUTE.search(prompt) and not (minutes and minutes["half"]):
        return 30
    if match := _SECONDS.search(prompt):
        high = int(match["high"])
        return (int(match["low"]) + high) // 2 if match["low"] else high
    if minutes:
        return _value(minutes["number"]) * 60 + (30 if minutes["half"] else 0)
    return None


def _language(prompt: str) -> Language:
    for pattern, language in _LANGUAGE:
        if pattern.search(prompt):
            return language
    return language_of(prompt) or "en"


_MORE_DUTCH = word_set(
    "maak maken korte moeten zijn het een de en van voor met niet over verhalen filmpjes alle "
    "verschillende grappige ik je wil dat die op te ze hij zij was had maar toen naar"
)
_MORE_ENGLISH = word_set(
    "make generate short videos must be the a and of for with not about stories all different "
    "funny i you want that which on to they he she was had but then"
)
#: "Over" is English too, but hardly ever in a prompt.
_DUTCH = (DUTCH.common | _MORE_DUTCH) - (ENGLISH.common | _MORE_ENGLISH) | {"over"}
_ENGLISH = (ENGLISH.common | _MORE_ENGLISH) - (DUTCH.common | _MORE_DUTCH) - {"over"}


def language_of(text: str) -> Language | None:
    """Dutch or English, by its most common words. None when it can be either."""
    words = re.findall(r"[^\W\d_]+", text.lower())
    dutch = sum(word in _DUTCH for word in words)
    english = sum(word in _ENGLISH for word in words)
    if dutch == english:
        return None
    return "nl" if dutch > english else "en"


#: The style that is the default anyway, and who has to come up with it.
_NOISE = re.compile(
    r",?\s*\b(?:an?|een) (?:viral|virale)(?: one)?(?=\s*(?:,|\.|$))|\s*\b(?:viral|virale?|viraal)\b"
    r"|,?\s*\b(?:and |en )?(?:come up with|make up|invent|think of|bedenk|verzin)\b[^,.;!?]*"
    r"|,?\s*\beach one (?:is )?different\b",
    re.IGNORECASE,
)
_ABOUT_LENGTH = (
    r"(?:about|approximately|around|roughly|ongeveer|circa|zo['’]?n|of|for|van|elk|per stuk|each)"
)
#: What stands before a length and belongs to it.
_BEFORE_LENGTH = re.compile(
    rf",?\s*\b(?:(?:and |en )?(?:make|maak|hou|keep) (?:it|the video|them|hem|de video|ze)\s*)?"
    rf"(?:{_ABOUT_LENGTH}\s+)*$",
    re.IGNORECASE,
)
_AFTER_LENGTH = re.compile(r"^(?:je)?\s*\b(?:long|each|lang|per stuk|elk)?\b", re.IGNORECASE)
#: "A Roblox video": the subject is Roblox.
_FORM = re.compile(
    rf"^(?:{_NUMBER}\s+)?(?:short |korte? |different |verschillende )*", re.IGNORECASE
)
_FORM_END = re.compile(
    r"\s+(?:video['’]?s?|shorts?|clips?|filmpjes?|reels?|tiktoks?|films?|movies?)$", re.IGNORECASE
)


def _without_length(text: str) -> str:
    for pattern in (_MINUTES, _HALF_MINUTE, _SECONDS):
        if match := pattern.search(text):
            before = _BEFORE_LENGTH.sub("", text[: match.start()])
            text = f"{before} {_AFTER_LENGTH.sub('', text[match.end() :])}"
    return text


def _without_language(text: str) -> str:
    for pattern, _ in _LANGUAGE:
        text = re.sub(rf",?\s*(?:\bin (?:het )?)?{pattern.pattern}", "", text, flags=re.IGNORECASE)
    return text


def _subject(prompt: str) -> str:
    """What it is about, for on the screen. The AI gets the whole prompt."""
    sentences = [part for part in re.split(r"(?<=[.!?])\s+", prompt) if part]
    kept = [part for part in sentences if not _FORM_ONLY.match(part.rstrip(".! "))] or sentences
    cleaned: list[str] = []
    for sentence in kept:
        text = _without_language(_without_length(_NOISE.sub("", _FOR_WHERE.sub("", sentence))))
        if not cleaned:
            if about := _ABOUT.search(text):
                text = text[about.end() :]
            else:
                text = _FORM.sub("", _COMMAND.sub("", text, count=1).strip(" .,:;-"))
            text = _FORM_END.sub("", text.strip(" .,:;-"))
        if text := text.strip(" .,:;-"):
            cleaned.append(text)
    return re.sub(r"\s+([,.])", r"\1", " ".join(". ".join(cleaned).split())) or prompt
