"""The kinds of moving pictures."""

from __future__ import annotations

from ..base import Setting
from .course import Course
from .flat import Hills, Window
from .indoors import Corridor, Room
from .outside import Forest, Meeting, Street, Tower
from .stage import Stage
from .things import Map, Sea, Space, Thing
from .town import Town

SETTINGS: dict[str, type[Setting]] = {
    setting.name: setting
    for setting in (
        *(Stage, Course, Tower, Town, Room, Corridor, Street, Forest, Meeting, Thing),
        *(Space, Sea, Map, Hills, Window),
    )
}
