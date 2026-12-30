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
import ipaddress
import json
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..errors import JobError

log = logging.getLogger(__name__)

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"

#: Prompt file in ``trendknip/prompts/``. A changed prompt gets a new version.
PROMPT_VERSION = "highlight_v2"

MAX_TITLE = 100
MAX_TEXT = 300


class ProviderError(JobError):
    """A provider cannot do its work. ``code`` is one of the ``ai_`` codes in docs/API.md."""


class BadAnswer(ValueError):
    """The model answered, but not with a complete object that fits the schema."""


# --------------------------------------------------------------------------
# Contracts
# --------------------------------------------------------------------------

#: What providers are asked to enforce while generating. Limits on numbers are
#: left out, because not every provider accepts them; ClipCandidate checks those.
ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "clips": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "start_word_index": {"type": "integer"},
                    "end_word_index": {"type": "integer"},
                    "title": {"type": "string"},
                    "hook": {"type": "string"},
                    "score": {"type": "integer"},
                    "reason": {"type": "string"},
                },
                "required": [
                    "start_word_index",
                    "end_word_index",
                    "title",
                    "hook",
                    "score",
                    "reason",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["clips"],
    "additionalProperties": False,
}


class ClipCandidate(BaseModel):
    """One proposed clip."""

    model_config = ConfigDict(strict=True, extra="forbid")

    start_word_index: int = Field(ge=0)
    end_word_index: int = Field(ge=0)
    title: str
    hook: str
    score: int = Field(ge=0, le=100)
    reason: str

    @field_validator("title", "hook", "reason")
    @classmethod
    def _one_line(cls, value: str) -> str:
        return " ".join(value.split())[:MAX_TEXT]

    @field_validator("title")
    @classmethod
    def _short(cls, value: str) -> str:
        return value[:MAX_TITLE]


class ClipCandidates(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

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

    def clamp(self, index: int) -> int:
        return max(self.first_word, min(index, self.last_word))


@dataclass
class DetectionConfig:
    min_duration_s: float = 20.0
    max_duration_s: float = 90.0
    max_clips: int = 10
    #: Wishes of the user, such as "mostly funny moments".
    extra_instructions: str = ""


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

    def __init__(self, model: str, *, api_key: str | None = None, base_url: str | None = None):
        """``base_url`` is None for the address of the service itself.

        Every provider names that address explicitly. Left to the SDKs, an
        environment variable could send the key and the transcript elsewhere.
        """
        self.model = model
        self.api_key = api_key
        self.base_url = base_url

    @property
    def requires_key(self) -> bool:
        return True

    # -- to implement ------------------------------------------------------

    @abstractmethod
    async def _complete(self, system: str, user: str) -> str:
        """Send one prompt and return the raw answer.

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
        if self.base_url and _host(self.base_url) is None:
            raise ProviderError("ai_unreachable", f"The address for {self.name} is not valid.")

    def check_ready(self) -> None:
        """Raise when settings are missing, before any work starts."""
        self._check_access()
        if not self.model:
            raise ProviderError("ai_model_missing", f"No model is chosen for {self.name}.")

    async def list_models(self) -> list[ModelChoice]:
        self._check_access()
        return await self._guarded(self._list_models())

    def request_id(self, window: TranscriptWindow, config: DetectionConfig) -> str:
        """The same for the same question to the same model."""
        question = [self.name, self.base_url, self.model, load_prompt()]
        question.append(render_window_prompt(window, config))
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
        system = load_prompt()
        user = render_window_prompt(window, config)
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


def is_possible_key(value: str) -> bool:
    """Whether a key can be sent in a header at all."""
    return value.isascii() and value.isprintable()


def _host(url: str | None) -> str | None:
    """The host in a web address, or None when the address makes no sense."""
    try:
        parts = urlsplit(url or "")
        _ = parts.port  # raises for an impossible port
    except ValueError:
        return None
    return parts.hostname if parts.scheme in ("http", "https") else None


def is_this_computer(url: str | None) -> bool:
    return _host(url) in ("localhost", "127.0.0.1", "::1")


def is_own_network(url: str | None) -> bool:
    """Whether an address is on this computer or in the user's own network."""
    host = _host(url) or ""
    if host == "localhost" or host.endswith(".local"):
        return True
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return False


# --------------------------------------------------------------------------
# Prompt and answer
# --------------------------------------------------------------------------


def load_prompt() -> str:
    return (PROMPT_DIR / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8")


def render_window_prompt(window: TranscriptWindow, config: DetectionConfig) -> str:
    """Build the user message for one transcript window."""
    parts = [
        f"The section holds words {window.first_word} to {window.last_word}.",
        f"Clip length must be between {config.min_duration_s:.0f} and "
        f"{config.max_duration_s:.0f} seconds.",
        f"Return at most {config.max_clips} clips.",
    ]
    if window.speakers:
        parts.append(f"Speaker labels are shown inline: {', '.join(window.speakers)}.")
    if wishes := without_tags(config.extra_instructions).strip():
        parts.append(f"<wishes>\n{wishes}\n</wishes>")
    parts.append(f"<transcript>\n{window.text}\n</transcript>")
    return "\n\n".join(parts)


def without_tags(text: str) -> str:
    """Remove angle brackets, so no text can close the block it is quoted in."""
    return text.replace("<", "").replace(">", "")


def parse_answer(raw: str, window: TranscriptWindow) -> list[ClipCandidate]:
    """Validate a raw answer and clamp the indices into the window."""
    try:
        clips = ClipCandidates.model_validate(extract_json_object(raw)).clips
    except ValidationError as exc:
        # Only the place and the rule: the rejected values quote the transcript.
        problems = [
            f"{_place(error['loc'])}: {error['msg']}"
            for error in exc.errors(include_input=False, include_url=False)[:5]
        ]
        raise BadAnswer("; ".join(problems)) from None

    accepted: list[ClipCandidate] = []
    for clip in clips:
        clip.start_word_index = window.clamp(clip.start_word_index)
        clip.end_word_index = window.clamp(clip.end_word_index)
        if clip.end_word_index > clip.start_word_index:
            accepted.append(clip)
    return accepted


def _place(location: tuple[int | str, ...]) -> str:
    """Where an answer is wrong. The model makes up unknown names, so those stay out."""
    known = {"clips", *ClipCandidate.model_fields}
    return ".".join(
        str(part) if isinstance(part, int) or part in known else "unknown field"
        for part in location
    )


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
        return json.JSONDecoder().raw_decode(text, start)[0]
    except json.JSONDecodeError as exc:
        raise BadAnswer(f"invalid JSON: {exc.msg} at character {exc.pos}") from None
    except (ValueError, RecursionError):  # endless digits, or endless brackets
        raise BadAnswer("invalid JSON: a value is far too large") from None
