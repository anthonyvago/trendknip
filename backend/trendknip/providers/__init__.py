"""LLM providers for highlight detection.

Ollama on a computer of the user, behind an interface that leaves room for another one.
"""

from __future__ import annotations

from typing import Literal

from ..addresses import is_this_computer
from ..config import AI_PROVIDERS as PROVIDER_NAMES
from ..config import Settings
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
    if name == "ollama":
        from .ollama_provider import OllamaProvider

        return OllamaProvider
    raise ValueError(f"Unknown provider {name!r}.")


def build_provider(name: str, settings: Settings) -> LLMProvider:
    """Construct a provider with its settings."""
    chosen = settings.provider(name)
    return _provider_class(name)(chosen.model, base_url=chosen.base_url or None)


def needs_notice(
    settings: Settings, name: str | None = None, *, about: Literal["text", "pictures"] = "text"
) -> bool:
    """Whether text or pictures would go to a server the user was not told about (13.3).

    Only a server on this computer needs no notice. In the user's own network the text
    still leaves the computer.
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
    return not is_this_computer(server)


def detection_config(settings: Settings) -> DetectionConfig:
    return DetectionConfig(
        min_duration_s=settings.clips.min_duration_s,
        max_duration_s=settings.clips.max_duration_s,
        max_clips=settings.clips.max_clips,
        extra_instructions=settings.clips.extra_instructions,
        channel_topic=settings.clips.channel_topic,
    )
