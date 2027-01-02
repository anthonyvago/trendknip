"""Ollama provider — the fully-local path.

Talks to Ollama's HTTP API directly rather than through its SDK, keeping the
dependency surface to httpx (already required elsewhere).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .base import (
    BadAnswer,
    LLMProvider,
    ModelChoice,
    ProviderError,
    is_redirect,
)

#: Reading a window and answering is slow on consumer hardware.
_REQUEST_TIMEOUT = httpx.Timeout(900.0, connect=5.0)
_LIST_TIMEOUT = httpx.Timeout(5.0)
#: A pull reports nothing while it checks a large file.
_PULL_TIMEOUT = httpx.Timeout(300.0, connect=5.0)

#: Room for the answer in the context, in tokens.
_ANSWER_TOKENS = 4096


def is_cloud_model(name: str) -> bool:
    """Whether Ollama runs this model on its own servers instead of on this computer.

    The rule comes from Ollama itself (``internal/modelref``): the tag is ``cloud``
    or ends in ``-cloud``.
    """
    tag = name.rpartition("/")[2].partition(":")[2].lower()
    return tag == "cloud" or tag.endswith("-cloud")


class OllamaProvider(LLMProvider):
    name = "ollama"
    # A local model already uses the whole computer, and copes better with less text.
    window_s = 4 * 60
    concurrency = 1

    @property
    def requires_key(self) -> bool:
        return False

    def check_ready(self) -> None:
        super().check_ready()
        # People choose Ollama because nothing leaves their computer.
        if is_cloud_model(self.model):
            raise ProviderError("ai_model_missing", "This Ollama model runs in the cloud.")

    def _client(self, timeout: httpx.Timeout) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.address, timeout=timeout, **self._http_options())

    async def _complete(self, system: str, user: str) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "format": self.answer_schema,
            "options": {"num_ctx": _context_size(system + user)},
        }
        if self.unload_after:
            # Another program may want the graphics card next, such as ComfyUI.
            payload["keep_alive"] = 0
        try:
            async with self._client(_REQUEST_TIMEOUT) as client:
                response = await client.post("/api/chat", json=payload)
                response.raise_for_status()
                answer = response.json()
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        if answer.get("done_reason") == "length":
            raise BadAnswer("it stopped early (length)")
        return str(answer["message"]["content"])

    async def _list_models(self) -> list[ModelChoice]:
        try:
            async with self._client(_LIST_TIMEOUT) as client:
                response = await client.get("/api/tags")
                response.raise_for_status()
                names = [
                    model["name"]
                    for model in response.json()["models"]
                    # Set for models that only point to another server, whatever their name.
                    if not (model.get("remote_host") or model.get("remote_model"))
                    and not is_cloud_model(model["name"])
                ]
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        return [ModelChoice(name, name) for name in sorted(names)]

    async def pull(self, model: str) -> AsyncIterator[dict[str, Any]]:
        """Download a model, yielding ``completed``, ``total``, and ``status``.

        Ollama stops the download when this generator is closed.
        """
        self._check_access()
        try:
            async with (
                self._client(_PULL_TIMEOUT) as client,
                client.stream("POST", "/api/pull", json={"model": model}) as response,
            ):
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    update = json.loads(line)
                    if "error" in update:
                        raise ProviderError("ai_model_missing", "Ollama could not fetch the model.")
                    yield {
                        "completed": update.get("completed", 0),
                        "total": update.get("total", 0),
                        "status": str(update.get("status", "")),
                    }
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        except (ValueError, TypeError, AttributeError) as exc:
            raise ProviderError("ai_bad_answer", "This is not an answer of Ollama.") from exc


def _context_size(text: str) -> int:
    """Tokens needed for a prompt. Ollama silently cuts off what does not fit.

    The index tags are mostly digits and brackets, which cost about a token for
    every one and a half characters.
    """
    needed = int(len(text) / 1.5) + _ANSWER_TOKENS
    return -(-needed // 2048) * 2048


def _reason(response: httpx.Response) -> str:
    """What Ollama says about an error. Only to recognise it: it can hold paths."""
    try:
        return str(response.json()["error"])
    except (ValueError, KeyError, TypeError, httpx.ResponseNotRead):
        return ""


def _translate(exc: httpx.HTTPError) -> ProviderError:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if is_redirect(status):
            return ProviderError("ai_unreachable", "The address points to another server.")
        if status == 404:
            return ProviderError("ai_model_missing", "Ollama does not have this model.")
        if "flash_attn" in _reason(exc.response):
            return ProviderError(
                "ai_ollama_settings", "Two settings of Ollama do not fit together."
            )
        # Too little memory, or a model that cannot chat.
        return ProviderError("ai_model_unusable", f"Ollama cannot run this model ({status}).")
    if isinstance(exc, httpx.ReadTimeout):
        return ProviderError("ai_model_slow", "The model did not answer in time.")
    return ProviderError("ai_unreachable", f"Ollama is unreachable ({type(exc).__name__}).")
