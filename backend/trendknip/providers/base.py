"""LLM provider abstraction.

Highlight detection is the one place TrendKnip asks a language model to make a
judgement call, so the interface is deliberately narrow: a window of transcript
goes in, a validated list of clip candidates comes out.

Two design choices carry most of the weight:

**Word indices, not seconds.** The model returns ``start_word_index`` /
``end_word_index``. Timing is then looked up from measured word timestamps, so a
model that is bad at arithmetic — which they all are — cannot produce a clip
that starts at the wrong moment.

**Validate, then retry with the error.** Small local models break the schema
often enough that a single retry carrying the validation message turns most
failures into successes. That loop lives here so every provider inherits it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from abc import ABC, abstractmethod
from bisect import bisect_right
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator

from .. import addresses
from ..config import DEFAULT_ADDRESSES
from ..errors import JobError

log = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"

#: Prompt file in ``trendknip/prompts/``. A changed prompt gets a new version.
PROMPT_VERSION = "highlight_v3"

#: Older versions, of which stored answers are used again.
OLD_PROMPT_VERSIONS = ("highlight_v2",)

MAX_TEXT = 500
MAX_ITEMS = 10

#: More from one part of a video are never all good.
MAX_CLIPS_PER_WINDOW = 5

#: The prompt asks to leave out what is worse than this.
MIN_AI_SCORE = 50

#: Names of languages for a model. Others are left to the model.
LANGUAGES = {
    "nl": "Dutch",
    "en": "English",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "pt": "Portuguese",
    "pl": "Polish",
    "tr": "Turkish",
}

#: Keeps the parts of one emoji together.
ZERO_WIDTH_JOINER = "\u200d"
_TERMINAL_CODE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

#: How many words of a quote are looked up in the transcript.
QUOTE_WORDS = 6
MIN_QUOTE_WORDS = 3


class ProviderError(JobError):
    """A provider cannot do its work. ``code`` is one of the ``ai_`` codes in docs/API.md."""


class BadAnswer(ValueError):
    """The model answered, but not with a complete object that fits the schema."""


# --------------------------------------------------------------------------
# Contracts
# --------------------------------------------------------------------------

_INTEGER = {"type": "integer"}
_STRING = {"type": "string"}
_STRINGS = {"type": "array", "items": _STRING}
_CLIP = {
    "start_word_index": _INTEGER,
    "hook": _STRING,
    "payoff_word_index": _INTEGER,
    "payoff": _STRING,
    "score": _INTEGER,
    "reason": _STRING,
    "titles": _STRINGS,
    "opening_text": _STRING,
    "description": _STRING,
    "hashtags": _STRINGS,
}

#: What providers are asked to enforce while generating. Limits on numbers and lengths
#: are left out, because not every provider accepts them; ``parse_answer`` repairs those.
ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "clips": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": _CLIP,
                "required": list(_CLIP),
                "additionalProperties": False,
            },
        }
    },
    "required": ["clips"],
    "additionalProperties": False,
}


class ClipCandidate(BaseModel):
    """One proposed clip. It ends with the sentence that is its point."""

    start_word_index: int = Field(ge=0)
    end_word_index: int = Field(ge=0)
    score: int = Field(ge=0, le=100)
    titles: list[str] = []
    hook: str = ""
    reason: str = ""
    opening_text: str = ""
    description: str = ""
    hashtags: list[str] = []

    @model_validator(mode="before")
    @classmethod
    def _of_version_2(cls, data: Any) -> Any:
        """Answers that were stored by version 0.1.0 have one title."""
        if isinstance(data, dict) and "title" in data:
            data = {**data, "titles": [data["title"]]}
            del data["title"]
        return data


class ClipCandidates(BaseModel):
    clips: list[ClipCandidate]


@dataclass
class TranscriptWindow:
    """A slice of transcript presented to the model.

    ``first_word`` lets a provider work on a window while still reporting
    indices in the full transcript's coordinate space.
    """

    text: str
    first_word: int
    last_word: int
    duration_s: float = 0.0
    speakers: list[str] = field(default_factory=list)
    #: What was said, to look up a quote.
    words: list[str] = field(default_factory=list)
    #: Words that come back in the whole video, which show what it is about.
    subjects: list[str] = field(default_factory=list)
    #: Of the transcript, such as "nl". Empty when it is not known.
    language: str = ""
    #: The first word of every line, when only those have a number in the text.
    lines: list[int] = field(default_factory=list)


@dataclass
class DetectionConfig:
    min_duration_s: float = 8.0
    max_duration_s: float = 90.0
    max_clips: int = 10
    #: Wishes of the user, such as "mostly funny moments".
    extra_instructions: str = ""
    #: What the channel is about, in the words of the user.
    channel_topic: str = ""


@dataclass
class ModelChoice:
    """A model the user can pick."""

    id: str
    name: str


# --------------------------------------------------------------------------
# Base provider
# --------------------------------------------------------------------------


class LLMProvider(ABC):
    """Base class for highlight-detection providers."""

    #: Stable identifier, matching the key used in settings.
    name: str = ""
    #: Seconds of speech per request, and how many requests run side by side.
    window_s: float = 8 * 60
    concurrency: int = 3
    #: Whether only the first word of a sentence gets a number, instead of every word.
    by_line: bool = False
    #: What helps against no answer depends on whose computer it is.
    unreachable_code: str = "ai_unreachable"
    prompt_version: str = PROMPT_VERSION
    old_prompt_versions: tuple[str, ...] = OLD_PROMPT_VERSIONS
    max_clips_per_window: int = MAX_CLIPS_PER_WINDOW

    def __init__(self, model: str, *, api_key: str | None = None, base_url: str | None = None):
        """``base_url`` is None for the address of the service itself.

        Every provider names that address explicitly. Left to the SDKs, an
        environment variable could send the key and the transcript elsewhere.
        """
        self.model = model
        self.api_key = api_key
        self.base_url = base_url

    @property
    def address(self) -> str:
        return self.base_url or DEFAULT_ADDRESSES[self.name]

    @property
    def requires_key(self) -> bool:
        return True

    def _http_options(self) -> dict[str, Any]:
        """Settings for the HTTP client of every provider.

        A redirect would pass the transcript, and for some services the key, on to a
        server nobody chose. A proxy from the settings of the computer has no business
        between the app and an address in the user's own network.
        """
        return {"follow_redirects": False, "trust_env": not addresses.is_private(self.address)}

    # -- to implement ------------------------------------------------------

    @abstractmethod
    async def _complete(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        images: Sequence[bytes] = (),
    ) -> str:
        """Send one prompt and return the raw answer. ``schema`` is by default the one for
        highlights. ``images`` are JPEG files that go along with it.

        Raises :class:`BadAnswer` when the answer is incomplete, and
        :class:`ProviderError` for everything a second try would not fix.
        """

    @abstractmethod
    async def _list_models(self) -> list[ModelChoice]:
        """Ask the provider which models it offers. Must not cost tokens."""

    # -- shared behaviour --------------------------------------------------

    def _check_access(self) -> None:
        if self.requires_key and not self.api_key:
            raise ProviderError("ai_no_key", f"No API key is set for {self.name}.")
        if self.api_key and not is_possible_key(self.api_key):
            raise ProviderError("ai_bad_key", f"The key for {self.name} has impossible characters.")
        try:
            addresses.check(self.address)
        except addresses.AddressError as exc:
            raise ProviderError(
                self.unreachable_code, f"The address for {self.name} is not usable: {exc}"
            ) from exc

    def check_ready(self) -> None:
        """Raise when settings are missing, before any work starts."""
        self._check_access()
        if not self.model:
            raise ProviderError("ai_model_missing", f"No model is chosen for {self.name}.")

    async def list_models(self) -> list[ModelChoice]:
        self._check_access()
        return await self._guarded(self._list_models())

    def request_ids(self, window: TranscriptWindow, config: DetectionConfig) -> list[str]:
        """The same for the same question to the same model: first of this version, and
        then of older ones, whose answers were paid for and can still be used."""
        return [
            self._request_id(load_prompt(version), self._question(window, config, version))
            for version in (self.prompt_version, *self.old_prompt_versions)
        ]

    def _question(self, window: TranscriptWindow, config: DetectionConfig, version: str) -> str:
        return render_window_prompt(window, config, version, max_clips=self.max_clips_per_window)

    def _request_id(self, system: str, user: str) -> str:
        question = [self.name, self.base_url, self.model, system, user]
        return hashlib.sha256(json.dumps(question).encode()).hexdigest()[:32]

    async def _guarded[T](self, request: Awaitable[T]) -> T:
        """Turn whatever an odd answer causes in an SDK into a normal error."""
        try:
            return await request
        except (ProviderError, BadAnswer):
            raise
        except Exception as exc:
            # The message can quote the answer, and with it the transcript.
            log.warning("Unexpected answer from %s (%s).", self.name, type(exc).__name__)
            raise ProviderError(
                "ai_bad_answer", f"{self.name} gave an unexpected answer ({type(exc).__name__})."
            ) from exc

    async def detect_highlights(
        self, window: TranscriptWindow, config: DetectionConfig
    ) -> list[ClipCandidate]:
        """Ask the model for clip candidates in ``window``, validating the answer.

        One retry is attempted when the answer does not fit the schema, feeding
        the validation error back so the model can correct itself.
        """
        self.check_ready()
        system = load_prompt(self.prompt_version)
        user = self._question(window, config, self.prompt_version)
        try:
            return parse_answer(await self._guarded(self._complete(system, user)), window)
        except BadAnswer as first:
            log.warning("%s gave an unusable answer (%s); asking again.", self.name, str(first))
            user += (
                f"\n\nYour previous answer could not be used: {first}\n"
                "Answer again with only the corrected JSON object."
            )
        try:
            return parse_answer(await self._guarded(self._complete(system, user)), window)
        except BadAnswer as second:
            raise ProviderError(
                "ai_bad_answer", f"{self.name} gave an unusable answer twice: {second}"
            ) from second

    async def can_see(self) -> bool:
        """Whether the chosen model understands pictures. Must not cost tokens.

        True when the service does not say: then the question itself shows it.
        """
        return True

    async def ask[T](
        self,
        system: str,
        user: str,
        schema: dict[str, Any],
        read: Callable[[Any], T],
        images: Sequence[bytes] = (),
    ) -> T:
        """Ask something else than highlights.

        ``read`` makes something of the JSON object, and raises :class:`BadAnswer` when it
        cannot. Then there is one more attempt.
        """
        self.check_ready()
        try:
            return read(
                extract_json_object(
                    await self._guarded(self._complete(system, user, schema, images))
                )
            )
        except BadAnswer as first:
            log.warning("%s gave an unusable answer (%s); asking again.", self.name, str(first))
            user += (
                f"\n\nYour previous answer could not be used: {first}\n"
                "Answer again with only the corrected JSON object."
            )
        try:
            return read(
                extract_json_object(
                    await self._guarded(self._complete(system, user, schema, images))
                )
            )
        except BadAnswer as second:
            raise ProviderError(
                "ai_bad_answer", f"{self.name} gave an unusable answer twice: {second}"
            ) from second


def is_redirect(status: int | None) -> bool:
    return status is not None and 300 <= status < 400


def is_possible_key(value: str) -> bool:
    """Whether a key can be sent in a header at all."""
    return value.isascii() and value.isprintable()


# --------------------------------------------------------------------------
# Prompt and answer
# --------------------------------------------------------------------------


def load_prompt(version: str = PROMPT_VERSION) -> str:
    return (PROMPT_DIR / f"{version}.txt").read_text(encoding="utf-8")


def render_window_prompt(
    window: TranscriptWindow,
    config: DetectionConfig,
    version: str = PROMPT_VERSION,
    *,
    max_clips: int = MAX_CLIPS_PER_WINDOW,
) -> str:
    """Build the user message for one transcript window."""
    shortest, longest = f"{config.min_duration_s:.0f}", f"{config.max_duration_s:.0f}"
    parts = [f"The section holds words {window.first_word} to {window.last_word}."]
    old = version in OLD_PROMPT_VERSIONS
    if not old:
        parts += [
            f"A moment lasts at least {shortest} and at most {longest} seconds.",
            f"Return at most {min(config.max_clips, max_clips)} clips, and only the best.",
        ]
    else:
        parts += [
            f"Clip length must be between {shortest} and {longest} seconds.",
            f"Return at most {config.max_clips} clips.",
        ]
    if window.speakers:
        parts.append(f"Speaker labels are shown inline: {', '.join(window.speakers)}.")
    if window.subjects and not old:
        subjects = without_tags(", ".join(window.subjects))
        parts.append(f"<subjects>\n{subjects}\n</subjects>")
    if not old and (channel := without_tags(config.channel_topic).strip()):
        parts.append(f"<channel>\n{channel}\n</channel>")
    if wishes := without_tags(config.extra_instructions).strip():
        parts.append(f"<wishes>\n{wishes}\n</wishes>")
    parts.append(f"<transcript>\n{window.text}\n</transcript>")
    if window.lines and (language := LANGUAGES.get(window.language)):
        # A small model forgets this when it is only in the instructions.
        parts.append(f"The transcript is in {language}, so write in {language}.")
    return "\n\n".join(parts)


def without_tags(text: str) -> str:
    """Remove angle brackets, so no text can close the block it is quoted in."""
    return text.replace("<", "").replace(">", "")


def parse_answer(raw: str, window: TranscriptWindow) -> list[ClipCandidate]:
    """Read an answer. Only a place in the transcript is needed; the rest can be repaired.

    One unusable clip does not lose the others. Without any usable one, the model has to
    try again.
    """
    answer = extract_json_object(raw)
    clips = answer.get("clips") if isinstance(answer, dict) else None
    if not isinstance(clips, list):
        raise BadAnswer('there is no list "clips" in it')
    usable = [clip for given in clips if (clip := _read_clip(given, window))]
    if clips and not usable:
        # Never what was in it: that quotes the transcript.
        raise BadAnswer(
            "no clip has a usable start_word_index and payoff_word_index "
            f"between {window.first_word} and {window.last_word}"
        )
    return usable


def _read_clip(given: Any, window: TranscriptWindow) -> ClipCandidate | None:
    if not isinstance(given, dict):
        return None
    hook, payoff = _text(given.get("hook")), _text(given.get("payoff"))
    # Models copy words more reliably than numbers, so the quotes correct the numbers.
    start, start_said = _find(window, hook, _number(given.get("start_word_index")), at_end=False)
    end, end_said = _find(window, payoff, _number(given.get("payoff_word_index")), at_end=True)
    if start is None or end is None or end <= start:
        return None
    if start_said is False and end_said is False:
        return None  # made up
    score = _number(given.get("score"))
    return ClipCandidate(
        start_word_index=start,
        end_word_index=end,
        # Without a score it is still an answer, but not a recommendation.
        score=MIN_AI_SCORE if score is None else max(0, min(100, score)),
        titles=_texts(given.get("titles")),
        hook=hook,
        reason=_text(given.get("reason")),
        opening_text=_text(given.get("opening_text")),
        description=_text(given.get("description")),
        hashtags=_texts(given.get("hashtags")),
    )


def _find(
    window: TranscriptWindow, quote: str, index: int | None, *, at_end: bool
) -> tuple[int | None, bool | None]:
    """The first word of a quote, or the last one. Close to ``index`` when it is there twice.

    Also whether the quote was said. None when it is too short to tell.
    """
    said = None
    words = [_letters(word) for word in window.words]
    wanted = [text for word in quote.split() if (text := _letters(word))]
    wanted = wanted[-QUOTE_WORDS:] if at_end else wanted[:QUOTE_WORDS]
    if words and len(wanted) >= MIN_QUOTE_WORDS:
        shift = len(wanted) - 1 if at_end else 0
        places = [
            window.first_word + at + shift
            for at in range(len(words) - len(wanted) + 1)
            if words[at : at + len(wanted)] == wanted
        ]
        if places:
            return min(places, key=lambda at: abs(at - (index or 0))), True
        said = False
    if index is None or not window.first_word <= index <= window.last_word:
        return None, said
    if at_end and window.lines:
        # The number of a line is that of its first word, and the point ends with its last.
        following = bisect_right(window.lines, index)
        index = window.lines[following] - 1 if following < len(window.lines) else window.last_word
    return index, said


def _letters(word: str) -> str:
    return re.sub(r"[^\w]", "", word).casefold()


def _number(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and (match := re.match(r"\s*-?\d{1,9}", value)):
        value = match.group()  # such as "82/100"
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return None


def _text(value: Any) -> str:
    """One line of characters that can be shown and stored.

    Half an emoji cannot be written to a file, a terminal obeys control characters, and
    marks for the direction of writing make a text look like another one.
    """
    if not isinstance(value, str):
        return ""
    readable = "".join(
        character
        for character in _TERMINAL_CODE.sub("", without_tags(value))
        if character.isspace()
        or character == ZERO_WIDTH_JOINER
        or unicodedata.category(character)[0] != "C"
    )
    return " ".join(readable.split())[:MAX_TEXT]


def _texts(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [text for item in values[:MAX_ITEMS] if (text := _text(item))]


_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json_object(raw: str) -> Any:
    """Find the JSON object in an answer.

    Servers without support for a schema return whatever the model writes, which
    may be wrapped in a markdown fence or a sentence.
    """
    text = match.group(1) if (match := _JSON_FENCE.search(raw)) else raw
    start = text.find("{")
    if start == -1:
        raise BadAnswer("there is no JSON object in it")
    try:
        # Small models put real line ends inside a text.
        return json.JSONDecoder(strict=False).raw_decode(text, start)[0]
    except json.JSONDecodeError as exc:
        raise BadAnswer(f"invalid JSON: {exc.msg} at character {exc.pos}") from None
    except (ValueError, RecursionError):  # endless digits, or endless brackets
        raise BadAnswer("invalid JSON: a value is far too large") from None
