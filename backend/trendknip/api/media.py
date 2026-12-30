"""Placeholder on this branch; the real module comes from the clips part."""

from __future__ import annotations

from ..db.models import Source
from ..security import Security


def thumbnail_url(security: Security, source: Source) -> str | None:
    return None
