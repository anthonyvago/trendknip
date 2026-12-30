"""Settings the interface tests start with."""

from __future__ import annotations

from trendknip import config


def install() -> None:
    # Every other test starts past the first start; onboarding.spec.ts turns it back on.
    settings = config.load()
    settings.general.terms_accepted_at = "2026-12-30T12:00:00Z"
    settings.general.onboarding_done = True
    settings.general.language = "nl"
    config.save(settings)
