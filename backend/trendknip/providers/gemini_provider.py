"""Google Gemini provider."""

from __future__ import annotations

import httpx
import httpx2
from google import genai
from google.genai import errors, types

from .base import ANSWER_SCHEMA, BadAnswer, LLMProvider, ModelChoice, ProviderError

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com"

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

    def _client(self, timeout_ms: int) -> genai.Client:
        return genai.Client(
            # An environment variable could otherwise switch to Google Cloud.
            vertexai=False,
            api_key=self.api_key,
            http_options=types.HttpOptions(
                base_url=self.base_url or DEFAULT_BASE_URL, timeout=timeout_ms
            ),
        )

    async def _complete(self, system: str, user: str) -> str:
        try:
            async with self._client(TIMEOUT_MS).aio as client:
                response = await client.models.generate_content(
                    model=self.model,
                    contents=user,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        response_mime_type="application/json",
                        response_json_schema=ANSWER_SCHEMA,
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
            async with self._client(LIST_TIMEOUT_MS).aio as client:
                return [
                    ModelChoice(name, model.display_name or name)
                    async for model in await client.models.list()
                    if (name := (model.name or "").removeprefix("models/"))
                    and "generateContent" in (model.supported_actions or [])
                ]
        except (errors.APIError, *_NETWORK_ERRORS) as exc:
            raise _translate(exc) from exc


def _translate(exc: Exception) -> ProviderError:
    if not isinstance(exc, errors.APIError) or exc.code >= 500:
        return ProviderError("ai_unreachable", f"Gemini is unreachable ({type(exc).__name__}).")
    # Google answers 400 for a wrong key; the reason is in the details.
    if exc.code in (401, 403) or "API_KEY_INVALID" in str(exc.details):
        return ProviderError("ai_bad_key", "Google rejected the API key.")
    if exc.code == 404:
        return ProviderError("ai_model_missing", "Gemini does not offer this model.")
    if exc.code == 429:
        return ProviderError("ai_rate_limited", "The Gemini limit is used up.")
    return ProviderError("ai_bad_answer", f"Gemini refused the request ({exc.code}).")
