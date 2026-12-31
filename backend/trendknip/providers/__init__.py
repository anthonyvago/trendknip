"""LLM providers for highlight detection.

Four adapters behind one interface. ``openai`` is the widest of them: because
its base URL is configurable, it also serves OpenRouter, Groq, DeepSeek,
Together, and any local OpenAI-compatible server.
"""

from __future__ import annotations

from typing import Literal

from ..addresses import is_this_computer
from ..config import AI_PROVIDERS as PROVIDER_NAMES
from ..config import Settings, get_secret
from .base import (
    ClipCandidate,
    DetectionConfig,
    LLMProvider,
    ModelChoice,
    ProviderError,
    TranscriptWindow,
)

__all__ = [
    "PROVIDER_NAMES",
    "ClipCandidate",
    "DetectionConfig",
    "LLMProvider",
    "ModelChoice",
    "ProviderError",
    "TranscriptWindow",
    "build_provider",
    "detection_config",
    "needs_notice",
]


def _provider_class(name: str) -> type[LLMProvider]:
    # Imported on first use: together the SDKs take seconds to load, and most
    # starts of the app do not need them.
    if name == "anthropic":
        from .anthropic_provider import AnthropicProvider

        return AnthropicProvider
    if name == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider
    if name == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider
    if name == "ollama":
        from .ollama_provider import OllamaProvider

        return OllamaProvider
    raise ValueError(f"Unknown provider {name!r}.")


def build_provider(name: str, settings: Settings) -> LLMProvider:
    """Construct a provider with its settings and, if it uses one, its API key."""
    chosen = settings.provider(name)
    return _provider_class(name)(
        chosen.model,
        # Only a key that was entered for this very server.
        api_key=None if name == "ollama" else get_secret(name, chosen.base_url or None),
        base_url=chosen.base_url or None,
    )


def needs_notice(
    settings: Settings, name: str | None = None, *, about: Literal["text", "pictures"] = "text"
) -> bool:
    """Whether text or pictures would go to a server the user was not told about (13.3).

    Only a server on this computer needs no notice. In the user's own network the text
    still leaves the computer. The services themselves always need one.
    """
    name = name or settings.active_provider
    if name == "quick":
        return False
    server = settings.receiver(name)
    # Without a usable address nothing is sent. The start of the analysis explains that.
    general = settings.general
    told = general.ai_pictures_accepted if about == "pictures" else general.ai_notice_accepted
    if server is None or server in told:
        return False
    chosen = name == "ollama" or bool(settings.provider(name).base_url)
    return not (chosen and is_this_computer(server))


def detection_config(settings: Settings) -> DetectionConfig:
    return DetectionConfig(
        min_duration_s=settings.clips.min_duration_s,
        max_duration_s=settings.clips.max_duration_s,
        max_clips=settings.clips.max_clips,
        extra_instructions=settings.clips.extra_instructions,
        channel_topic=settings.clips.channel_topic,
    )
