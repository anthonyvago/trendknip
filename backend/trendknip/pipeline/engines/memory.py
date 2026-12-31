"""How much speech to do at once, so it fits next to the other programs of the user."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ... import system
from ...system import GPUInfo

log = logging.getLogger(__name__)

#: More at once hardly helps any more.
MOST = 8
MB = 1024**2


@dataclass(frozen=True)
class Needs:
    """Megabytes: the model by itself, and each piece that is done at once."""

    alone: int
    each: int

    def of(self, batch: int) -> int:
        return self.alone + batch * self.each


#: On the processor, with int8. PLACEHOLDER
PROCESSOR = {
    "tiny": Needs(500, 80),
    "base": Needs(600, 110),
    "small": Needs(1000, 210),
    "medium": Needs(2100, 450),
    "large-v3-turbo": Needs(2100, 600),
    "large-v3": Needs(3600, 750),
}
#: On an NVIDIA card, with float16. The numbers of large-v2 come from the documentation of
#: faster-whisper, and the others follow from the size of their files. When one is too low,
#: the engine tries again with less.
CARD = {
    "tiny": Needs(600, 100),
    "base": Needs(700, 100),
    "small": Needs(1_100, 150),
    "medium": Needs(2_600, 200),
    "large-v3-turbo": Needs(2_700, 230),
    "large-v3": Needs(4_300, 230),
}
#: Left alone for the system and other programs.
SPARE_MB = 1000


def batch_for(model: str, device: GPUInfo) -> int:
    """How many pieces to do at once: 1, 2, 4, or 8."""
    if device.accel == "cuda":
        table, total = CARD, device.vram_mb or 0
    else:
        table, total = PROCESSOR, system.available_memory_bytes() // MB
    needs, free = table[model], total - SPARE_MB
    batch = MOST
    while batch > 1 and needs.of(batch) > free:
        batch //= 2
    log.info("Doing %d pieces at once, with %d MB free.", batch, max(free, 0))
    return batch
