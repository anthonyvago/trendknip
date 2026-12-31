"""Choice of the H.264 encoder.

An encoder in the list of ffmpeg says nothing about this computer: the driver can be
too old or the chip can be missing. Only a real test encode counts.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from functools import lru_cache

from . import ffmpeg

log = logging.getLogger(__name__)

#: Grain and confetti would otherwise take 50 megabits per second, which no platform
#: keeps and some refuse. Not for every encoder: quality and a limit do not always mix.
MAX_BITS_PER_SECOND = 25_000_000
_LIMIT = ("-maxrate", str(MAX_BITS_PER_SECOND), "-bufsize", str(2 * MAX_BITS_PER_SECOND))


@dataclass(frozen=True)
class Encoder:
    name: str
    #: Arguments with ``{q}`` where the quality value goes. Lower is better.
    options: tuple[str, ...]
    pixel_format: str = "yuv420p"
    #: Added to the quality value, for an encoder that needs another one for the same look.
    shift: int = 0

    def args(self, crf: int) -> list[str]:
        # VideoToolbox counts the other way: 100 is best. Around 65 matches CRF 18.
        quality = max(1, 100 - 2 * crf) if self.name == "h264_videotoolbox" else crf + self.shift
        options = [option.format(q=quality) for option in self.options]
        return ["-c:v", self.name, *options, "-profile:v", "high", "-pix_fmt", self.pixel_format]


#: With one step more, this preset looks the same as "veryfast" on real videos (SSIM within
#: 0.001) for 40% less processor time. The files are larger, which hardly matters: the
#: platforms encode them again. The numbers are in SPECIFICATION.md, 8.3.
SOFTWARE = Encoder("libx264", ("-preset", "superfast", "-crf", "{q}", *_LIMIT), shift=1)

_NVENC = Encoder("h264_nvenc", ("-preset", "p5", "-rc", "vbr", "-cq", "{q}", "-b:v", "0", *_LIMIT))
_QSV = Encoder("h264_qsv", ("-preset", "slow", "-global_quality", "{q}"), "nv12")
_AMF = Encoder(
    "h264_amf",
    ("-quality", "quality", "-rc", "cqp", "-qp_i", "{q}", "-qp_p", "{q}", "-qp_b", "{q}"),
    "nv12",
)
_VIDEOTOOLBOX = Encoder("h264_videotoolbox", ("-q:v", "{q}"))


@lru_cache(maxsize=1)
def hardware_encoder() -> Encoder | None:
    """The first hardware encoder that really encodes a video on this computer."""
    candidates = (_VIDEOTOOLBOX,) if sys.platform == "darwin" else (_NVENC, _QSV, _AMF)
    for encoder in candidates:
        try:
            ffmpeg.run(
                [
                    *("-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=0.5"),
                    *encoder.args(crf=20),
                    *("-f", "null", "-"),
                ]
            )
        except ffmpeg.FFmpegError:
            continue
        log.info("Using the hardware encoder %s.", encoder.name)
        return encoder
    return None
