"""Ollama provider — the fully-local path.

Talks to Ollama's HTTP API directly rather than through its SDK, keeping the
dependency surface to httpx (already required elsewhere).
"""

from __future__ import annotations

import asyncio
import base64
import copy
import json
from collections.abc import AsyncIterator, Awaitable, Sequence
from typing import Any
from urllib.parse import urlsplit

import httpx

from ..addresses import is_private
from .base import (
    ANSWER_SCHEMA,
    BadAnswer,
    LLMProvider,
    ModelChoice,
    ProviderError,
    is_redirect,
)

#: Where Ollama listens, unless somebody changed that.
PORT = 11434

#: How long the model may read the question before the first word, and how long it may
#: stay silent after that. A processor needs minutes to read, but then keeps writing.
_FIRST_WORD_S = 900.0
_NEXT_WORD_S = 180.0
#: Meanwhile Ollama itself has to answer, so a computer that was turned off is noticed.
_ALIVE_EVERY_S = 20.0
_ALIVE_MISSES = 3
#: The waiting is done here, with the limits above.
_REQUEST_TIMEOUT = httpx.Timeout(None, connect=5.0)
_LIST_TIMEOUT = httpx.Timeout(5.0)
#: A pull reports nothing while it checks a large file.
_PULL_TIMEOUT = httpx.Timeout(300.0, connect=5.0)

#: Room for the answer in the context, in tokens. More is a model that repeats itself.
_ANSWER_TOKENS = 4096
#: For one picture. Most models use a few hundred.
_IMAGE_TOKENS = 1024


def _short_schema() -> dict[str, Any]:
    """Without the texts that the app can make itself. Writing takes a processor longest."""
    schema = copy.deepcopy(ANSWER_SCHEMA)
    clip = schema["properties"]["clips"]["items"]
    for name in ("opening_text", "description"):
        del clip["properties"][name]
        clip["required"].remove(name)
    return schema


_SCHEMA = _short_schema()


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
    unreachable_code = "ai_ollama_unreachable"
    # And on a processor, a long question takes minutes before the first word comes.
    by_line = True
    prompt_version = "highlight_lines_v1"
    old_prompt_versions = ()
    max_clips_per_window = 3

    def check_ready(self) -> None:
        super().check_ready()
        # People choose Ollama because nothing leaves their computer.
        if is_cloud_model(self.model):
            raise ProviderError("ai_model_missing", "This Ollama model runs in the cloud.")

    def _client(self, timeout: httpx.Timeout, address: str | None = None) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=address or self.address, timeout=timeout, **self._http_options()
        )

    async def _complete(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        images: Sequence[bytes] = (),
    ) -> str:
        pictures = {"images": [base64.b64encode(i).decode() for i in images]} if images else {}
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user, **pictures},
            ],
            "stream": True,
            # A model that thinks first, such as Gemma 4, uses up the room for its answer.
            "think": False,
            "format": schema or _SCHEMA,
            "options": {
                "num_ctx": _context_size(system + user, images=len(images)),
                "num_predict": _ANSWER_TOKENS,
            },
        }
        if self.unload_after:
            # Another program may want the graphics card next, such as ComfyUI.
            payload["keep_alive"] = 0
        written: list[str] = []
        try:
            async with self._client(_REQUEST_TIMEOUT) as client:
                request = client.build_request("POST", "/api/chat", json=payload)
                # Ollama only answers once the model has its first word.
                response = await self._patiently(
                    client.send(request, stream=True), limit_s=_FIRST_WORD_S
                )
                try:
                    if response.is_error:
                        await response.aread()
                    response.raise_for_status()
                    lines = response.aiter_lines()
                    while True:
                        line = await self._patiently(anext(lines, None), limit_s=_NEXT_WORD_S)
                        if line is None:
                            raise BadAnswer("it stopped halfway")
                        if not line.strip():
                            continue
                        part = json.loads(line)
                        if "error" in part:
                            raise _refusal(str(part["error"]), "during the answer")
                        written.append(str((part.get("message") or {}).get("content") or ""))
                        if part.get("done"):
                            break
                finally:
                    await response.aclose()
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        if part.get("done_reason") == "length":
            raise BadAnswer("it stopped early (length)")
        return "".join(written)

    async def _patiently[T](self, step: Awaitable[T], *, limit_s: float) -> T:
        """Wait for the model, for as long as Ollama itself still answers."""
        task = asyncio.ensure_future(step)
        clock = asyncio.get_running_loop().time
        end = clock() + limit_s
        misses = 0
        try:
            while True:
                pause = max(0.0, min(_ALIVE_EVERY_S, end - clock()))
                done, _ = await asyncio.wait({task}, timeout=pause)
                if done:
                    return task.result()
                if clock() >= end:
                    raise ProviderError("ai_model_slow", "The model did not answer in time.")
                misses = 0 if await self._is_alive() else misses + 1
                if misses == _ALIVE_MISSES:
                    raise ProviderError(
                        "ai_ollama_unreachable", "Ollama no longer answers during a question."
                    )
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def _is_alive(self) -> bool:
        try:
            async with self._client(_LIST_TIMEOUT) as client:
                await client.get("/api/version")
        except httpx.HTTPError:
            return False
        return True

    async def can_see(self) -> bool:
        try:
            async with self._client(_LIST_TIMEOUT) as client:
                response = await client.post("/api/show", json={"model": self.model})
                response.raise_for_status()
                return "vision" in response.json()["capabilities"]
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise ProviderError("ai_bad_answer", "Ollama did not describe the model.") from exc

    async def _list_models(self) -> list[ModelChoice]:
        try:
            names = await self._names(self.address)
        except httpx.ConnectError as exc:
            if (plain := without_https(self.address)) and await self._is_ollama(plain):
                raise ProviderError("ai_ollama_http", "Ollama only answers without https.") from exc
            raise _translate(exc) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500 and not is_redirect(exc.response.status_code):
                raise ProviderError("ai_not_ollama", "Another program answers here.") from exc
            raise _translate(exc) from exc
        except httpx.HTTPError as exc:
            raise _translate(exc) from exc
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ProviderError("ai_not_ollama", "Another program answers here.") from exc
        return [ModelChoice(name, name) for name in sorted(names)]

    async def _names(self, address: str) -> list[str]:
        async with self._client(_LIST_TIMEOUT, address) as client:
            response = await client.get("/api/tags")
            response.raise_for_status()
            return [
                str(model["name"])
                for model in response.json()["models"]
                # Set for models that only point to another server, whatever their name.
                if not (model.get("remote_host") or model.get("remote_model"))
                and not is_cloud_model(model["name"])
            ]

    async def _is_ollama(self, address: str) -> bool:
        try:
            await self._names(address)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            return False
        return True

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


def without_https(address: str) -> str | None:
    """The same address with http, where that is allowed: in the user's own network."""
    parts = urlsplit(address)
    if parts.scheme != "https" or not is_private(address):
        return None
    host = f"[{parts.hostname}]" if ":" in (parts.hostname or "") else parts.hostname
    return f"http://{host}:{parts.port or PORT}{parts.path}"


def _context_size(text: str, *, images: int = 0) -> int:
    """Tokens needed for a prompt. Ollama silently cuts off what does not fit.

    The index tags are mostly digits and brackets, which cost about a token for
    every one and a half characters.
    """
    needed = int(len(text) / 1.5) + images * _IMAGE_TOKENS + _ANSWER_TOKENS
    return -(-needed // 2048) * 2048


def _reason(response: httpx.Response) -> str:
    """What Ollama says about an error. Only to recognise it: it can hold paths."""
    try:
        return str(response.json()["error"])
    except (ValueError, KeyError, TypeError, httpx.ResponseNotRead):
        return ""


def _refusal(reason: str, when: str) -> ProviderError:
    if "flash_attn" in reason:
        return ProviderError("ai_ollama_settings", "Two settings of Ollama do not fit together.")
    # Too little memory, or a model that cannot chat.
    return ProviderError("ai_model_unusable", f"Ollama cannot run this model ({when}).")


def _translate(exc: httpx.HTTPError) -> ProviderError:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if is_redirect(status):
            return ProviderError("ai_ollama_unreachable", "The address points to another server.")
        if status == 404:
            return ProviderError("ai_model_missing", "Ollama does not have this model.")
        return _refusal(_reason(exc.response), str(status))
    return ProviderError("ai_ollama_unreachable", f"Ollama is unreachable ({type(exc).__name__}).")
