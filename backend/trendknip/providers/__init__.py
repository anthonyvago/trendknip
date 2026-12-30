"""LLM providers for highlight detection.

Four adapters behind one interface. ``openai`` is the widest of them: because
its base URL is configurable, it also serves OpenRouter, Groq, DeepSeek,
Together, and any local OpenAI-compatible server.
"""

from __future__ import annotations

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
]

PROVIDER_NAMES = ("anthropic", "openai", "gemini", "ollama")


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
        api_key=None if name == "ollama" else get_secret(name),
        base_url=chosen.base_url or None,
    )


def detection_config(settings: Settings) -> DetectionConfig:
    return DetectionConfig(
        min_duration_s=settings.clips.min_duration_s,
        max_duration_s=settings.clips.max_duration_s,
        max_clips=settings.clips.max_clips,
        extra_instructions=settings.clips.extra_instructions,
    )
