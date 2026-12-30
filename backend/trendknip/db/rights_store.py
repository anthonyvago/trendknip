"""Stand-in for the rights store of phase 4, so this branch works on its own.

Replace this file with the real one when merging: only ``Rights`` and
``get_rights`` are used by the publish code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass
class Rights:
    basis: Literal["own", "permission", "creative_commons"]
    note: str
    attribution: str
    confirmed_at: str


def get_rights(source_id: str) -> Rights | None:
    return None
