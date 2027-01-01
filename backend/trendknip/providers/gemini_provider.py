"""Google Gemini provider. Only the models with a free tier, see ``config``."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import httpx
import httpx2
from google import genai
from google.genai import errors, types

from ..config import FREE_GEMINI_MODELS
from .base import ANSWER_SCHEMA, BadAnswer, LLMProvider, ModelChoice, ProviderError, is_redirect

#: The SDK counts in milliseconds and has no limit of its own.
TIMEOUT_MS = 600_000
LIST_TIMEOUT_MS = 10_000

_DECLINED = {
    types.FinishReason.SAFETY,
    types.FinishReason.RECITATION,
    types.FinishReason.BLOCKLIST,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.SPII,
}

#: The SDK lets errors of its HTTP library through.
_NETWORK_ERRORS = (httpx.HTTPError, httpx2.HTTPError)


class GeminiProvider(LLMProvider):
    name = "gemini"

    @asynccontextmanager
    async def _client(self, timeout_ms: int) -> AsyncIterator[genai.client.AsyncClient]:
        # The SDK does not close a client it did not make.
        async with httpx2.AsyncClient(**self._http_options()) as http:
            client = genai.Client(
                # An environment variable could otherwise switch to Google Cloud.
                vertexai=False,
                api_key=self.api_key,
                http_options=types.HttpOptions(
                    base_url=self.address, timeout=timeout_ms, httpx_async_client=http
                ),
            )
            async with client.aio as calls:
                yield calls

    def check_ready(self) -> None:
        super().check_ready()
        if self.model not in FREE_GEMINI_MODELS:
            raise ProviderError("ai_model_missing", "This model is not free.")

    async def _complete(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        images: Sequence[bytes] = (),
    ) -> str:
        pictures = [types.Part.from_bytes(data=i, mime_type="image/jpeg") for i in images]
        try:
            async with self._client(TIMEOUT_MS) as client:
                response = await client.models.generate_content(
                    model=self.model,
                    contents=[*pictures, user] if pictures else user,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        response_mime_type="application/json",
                        response_json_schema=schema or ANSWER_SCHEMA,
                    ),
                )
        except (errors.APIError, *_NETWORK_ERRORS) as exc:
            raise _translate(exc) from exc

        if not response.candidates:
            # The prompt itself was blocked.
            raise ProviderError("ai_refused", "Gemini declined this transcript.")
        reason = response.candidates[0].finish_reason
        if reason in _DECLINED:
            raise ProviderError("ai_refused", "Gemini declined this transcript.")
        if reason != types.FinishReason.STOP:
            raise BadAnswer(f"it stopped early ({reason.value if reason else 'unknown'})")
        return response.text or ""

    async def _list_models(self) -> list[ModelChoice]:
        try:
            async with self._client(LIST_TIMEOUT_MS) as client:
                found = [
                    ModelChoice(name, model.display_name or name)
                    async for model in await client.models.list()
                    if (name := (model.name or "").removeprefix("models/"))
                    and "generateContent" in (model.supported_actions or [])
                    # The others could lead to a bill.
                    and name in FREE_GEMINI_MODELS
                ]
                return sorted(found, key=lambda model: FREE_GEMINI_MODELS.index(model.id))
        except (errors.APIError, *_NETWORK_ERRORS) as exc:
            raise _translate(exc) from exc


def _translate(exc: Exception) -> ProviderError:
    if not isinstance(exc, errors.APIError) or exc.code >= 500:
        return ProviderError("ai_unreachable", f"Gemini is unreachable ({type(exc).__name__}).")
    if is_redirect(exc.code):
        return ProviderError("ai_unreachable", "The address points to another server.")
    # Google answers 400 for a wrong key; the reason is in the details.
    if exc.code in (401, 403) or "API_KEY_INVALID" in str(exc.details):
        return ProviderError("ai_bad_key", "Google rejected the API key.")
    if exc.code == 404:
        return ProviderError("ai_model_missing", "Gemini does not offer this model.")
    if exc.code == 429:
        return ProviderError("ai_rate_limited", "The Gemini limit is used up.")
    return ProviderError("ai_bad_answer", f"Gemini refused the request ({exc.code}).")
