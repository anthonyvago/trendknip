"""Lets the AI that chooses highlights turn an idea into a style."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass

from ..config import Settings
from ..errors import JobCancelled
from ..pipeline.captions import clean_text
from ..providers import ProviderError, build_provider, needs_notice
from ..providers.base import BadAnswer, load_prompt

PROMPT_VERSION = "video_style_v1"
MAX_NAME = 40
MAX_LOOK = 600
_POLL_S = 0.2

SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "look": {"type": "string"}},
    "required": ["name", "look"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Written:
    name: str
    look: str


def is_available(settings: Settings) -> bool:
    """Whether there is an AI, and the user knows that texts go there."""
    return settings.active_provider != "quick" and not needs_notice(settings)


def write(idea: str, settings: Settings, *, cancelled: Callable[[], bool]) -> Written:
    """Raises :class:`ProviderError` when no usable answer comes."""
    if not is_available(settings):
        raise ProviderError("ai_no_key", "There is no AI that may be asked.")
    return asyncio.run(_until_cancelled(idea, settings, cancelled))


async def _until_cancelled(idea: str, settings: Settings, cancelled: Callable[[], bool]) -> Written:
    task = asyncio.create_task(_ask(idea, settings))
    while not task.done():
        await asyncio.wait({task}, timeout=_POLL_S)
        if cancelled():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            raise JobCancelled("Cancelled while the AI was asked.")
    return task.result()


async def _ask(idea: str, settings: Settings) -> Written:
    provider = build_provider(settings.active_provider, settings)
    system = load_prompt(PROMPT_VERSION)
    question = f"Idea for a style:\n{json.dumps(idea, ensure_ascii=False)}"
    for _attempt in range(2):
        try:
            return parse(await provider.ask(system, question, SCHEMA))
        except BadAnswer:
            question += "\n\nAnswer with only the JSON object."
    raise ProviderError("ai_bad_answer", "The AI gave no usable style.")


def parse(answer: str) -> Written:
    """Small models put text around the object, or forget a part of it."""
    start, end = answer.find("{"), answer.rfind("}")
    try:
        data = json.loads(answer[start : end + 1])
        name, look = clean_text(str(data["name"])), clean_text(str(data["look"]))
    except (ValueError, KeyError, TypeError) as exc:
        raise BadAnswer("it is not the object that was asked for") from exc
    if not name or len(look) < 10:
        raise BadAnswer("a part is empty")
    return Written(name[:MAX_NAME].strip(), look[:MAX_LOOK].strip())
