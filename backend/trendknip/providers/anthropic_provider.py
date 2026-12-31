"""Anthropic (Claude) provider."""

from __future__ import annotations

import base64
import logging
from collections.abc import Sequence
from typing import Any

import anthropic

from .base import ANSWER_SCHEMA, BadAnswer, LLMProvider, ModelChoice, ProviderError, is_redirect

# With ANTHROPIC_LOG=debug the SDK would write whole transcripts to the log.
logging.getLogger("anthropic").setLevel(logging.WARNING)

#: Room for the thinking of the model plus the answer. The highest value that
#: is safe without streaming.
MAX_TOKENS = 16_000

LIST_TIMEOUT_S = 10.0


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def _client(self) -> anthropic.AsyncAnthropic:
        return anthropic.AsyncAnthropic(
            api_key=self.api_key,
            base_url=self.address,
            http_client=anthropic.DefaultAsyncHttpxClient(**self._http_options()),
        )

    async def _complete(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        images: Sequence[bytes] = (),
    ) -> str:
        pictures: list[anthropic.types.ImageBlockParam] = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": base64.b64encode(image).decode(),
                },
            }
            for image in images
        ]
        try:
            async with self._client() as client:
                message = await client.messages.create(
                    model=self.model,
                    max_tokens=MAX_TOKENS,
                    system=system,
                    messages=[
                        {"role": "user", "content": [*pictures, {"type": "text", "text": user}]}
                    ]
                    if pictures
                    else [{"role": "user", "content": user}],
                    output_config={
                        "format": {"type": "json_schema", "schema": schema or ANSWER_SCHEMA}
                    },
                )
        except anthropic.APIError as exc:
            raise _translate(exc) from exc

        if message.stop_reason == "refusal":
            raise ProviderError("ai_refused", "Anthropic declined this transcript.")
        if message.stop_reason != "end_turn":
            # "max_tokens", "schema_enforcement_failed", and the like: the text
            # is incomplete even when it happens to parse.
            raise BadAnswer(f"it stopped early ({message.stop_reason})")
        return "".join(block.text for block in message.content if block.type == "text")

    async def _list_models(self) -> list[ModelChoice]:
        try:
            async with self._client().with_options(timeout=LIST_TIMEOUT_S, max_retries=0) as client:
                return [
                    ModelChoice(model.id, model.display_name)
                    async for model in client.models.list(limit=100)
                    if _is_usable(model)
                ]
        except anthropic.APIError as exc:
            raise _translate(exc) from exc


def _is_usable(model: anthropic.types.ModelInfo) -> bool:
    if model.lifecycle == "retired":
        return False
    return model.capabilities is None or model.capabilities.structured_outputs.supported


def _translate(exc: anthropic.APIError) -> ProviderError:
    match exc:
        case anthropic.AuthenticationError() | anthropic.PermissionDeniedError():
            return ProviderError("ai_bad_key", "Anthropic rejected the API key.")
        case anthropic.NotFoundError():
            return ProviderError("ai_model_missing", "Anthropic does not offer this model.")
        case anthropic.RateLimitError() | anthropic.PaymentRequiredError():
            return ProviderError("ai_rate_limited", "The Anthropic limit or credit is used up.")
        case anthropic.APIConnectionError() | anthropic.InternalServerError():
            return ProviderError(
                "ai_unreachable", f"Anthropic is unreachable ({type(exc).__name__})."
            )
    status = getattr(exc, "status_code", None)
    if is_redirect(status):
        return ProviderError("ai_unreachable", "The address points to another server.")
    return ProviderError("ai_bad_answer", f"Anthropic refused the request ({status}).")
