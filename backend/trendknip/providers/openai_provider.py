"""OpenAI-compatible provider.

Deliberately the widest adapter in TrendKnip. Because ``base_url`` is
configurable and the Chat Completions shape is a de-facto standard, this one
class also covers OpenRouter, Groq, DeepSeek, Together, Fireworks, vLLM, and a
local LM Studio server.
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Sequence
from typing import Any

import openai
from openai.types.chat import ChatCompletionContentPartParam
from openai.types.chat.completion_create_params import ResponseFormat

from ..addresses import is_private
from .base import (
    ANSWER_SCHEMA,
    BadAnswer,
    LLMProvider,
    ModelChoice,
    ProviderError,
    is_redirect,
)

log = logging.getLogger(__name__)

# With OPENAI_LOG=debug the SDK would write whole transcripts to the log.
logging.getLogger("openai").setLevel(logging.WARNING)

LIST_TIMEOUT_S = 10.0


def _formats(schema: dict[str, Any]) -> tuple[ResponseFormat | openai.Omit, ...]:
    """Not every compatible server knows every format, so weaker ones follow. The answer
    is validated either way."""
    return (
        {
            "type": "json_schema",
            "json_schema": {"name": "answer", "strict": True, "schema": schema},
        },
        {"type": "json_object"},
        openai.omit,
    )


#: The model list says nothing about what a model can do, so other kinds of
#: models are recognised by these words in their ID.
_OTHER_KINDS = (
    "audio",
    "dall-e",
    "embed",
    "image",
    "moderation",
    "realtime",
    "sora",
    "transcribe",
    "tts",
    "whisper",
)


class OpenAIProvider(LLMProvider):
    name = "openai"

    @property
    def requires_key(self) -> bool:
        # Servers at home usually have none. OpenAI itself always asks for one.
        return self.base_url is None or not is_private(self.base_url)

    def _client(self) -> openai.AsyncOpenAI:
        return openai.AsyncOpenAI(
            # Local servers ignore the key, but the SDK insists on one.
            api_key=self.api_key or "not-needed",
            base_url=self.address,
            http_client=openai.DefaultAsyncHttpxClient(**self._http_options()),
        )

    async def _complete(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        images: Sequence[bytes] = (),
    ) -> str:
        content: str | list[ChatCompletionContentPartParam] = user
        if images:
            addresses = [f"data:image/jpeg;base64,{base64.b64encode(i).decode()}" for i in images]
            content = [{"type": "text", "text": user}]
            content += [{"type": "image_url", "image_url": {"url": url}} for url in addresses]
        try:
            async with self._client() as client:
                completion = await self._create(client, system, content, schema or ANSWER_SCHEMA)
        except openai.APIError as exc:
            raise _translate(exc) from exc

        if not completion.choices:
            raise BadAnswer("it was empty")
        choice = completion.choices[0]
        if choice.finish_reason == "content_filter" or choice.message.refusal:
            raise ProviderError("ai_refused", "The AI service declined this transcript.")
        if choice.finish_reason == "length":
            raise BadAnswer("it stopped early (length)")
        return choice.message.content or ""

    async def _create(
        self,
        client: openai.AsyncOpenAI,
        system: str,
        user: str | list[ChatCompletionContentPartParam],
        schema: dict[str, Any],
    ) -> openai.types.chat.ChatCompletion:
        formats = _formats(schema)
        for index, response_format in enumerate(formats):
            try:
                return await client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    response_format=response_format,
                )
            except (openai.BadRequestError, openai.UnprocessableEntityError):
                if index == len(formats) - 1:
                    raise
                log.debug("The endpoint rejected a response format; trying a simpler one.")
        raise AssertionError("unreachable")

    async def _list_models(self) -> list[ModelChoice]:
        try:
            async with self._client().with_options(timeout=LIST_TIMEOUT_S, max_retries=0) as client:
                models = [model async for model in client.models.list()]
        except openai.APIError as exc:
            raise _translate(exc) from exc
        # Compatible servers may leave out the date.
        models.sort(key=lambda model: (-(getattr(model, "created", 0) or 0), model.id))
        return [
            ModelChoice(model.id, model.id)
            for model in models
            if not any(word in model.id.lower() for word in _OTHER_KINDS)
        ]


def _translate(exc: openai.APIError) -> ProviderError:
    match exc:
        case openai.AuthenticationError() | openai.PermissionDeniedError():
            return ProviderError("ai_bad_key", "The AI service rejected the API key.")
        case openai.NotFoundError():
            return ProviderError("ai_model_missing", "The AI service does not offer this model.")
        case openai.RateLimitError():
            return ProviderError("ai_rate_limited", "The limit or credit is used up.")
        case openai.APIConnectionError() | openai.InternalServerError():
            return ProviderError(
                "ai_unreachable", f"The AI service is unreachable ({type(exc).__name__})."
            )
    status = getattr(exc, "status_code", None)
    if is_redirect(status):
        return ProviderError("ai_unreachable", "The address points to another server.")
    if status == 402:  # OpenRouter and DeepSeek: no credit left
        return ProviderError("ai_rate_limited", "The credit is used up.")
    return ProviderError("ai_bad_answer", f"The AI service refused the request ({status}).")
