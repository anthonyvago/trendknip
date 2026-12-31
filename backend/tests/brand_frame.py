"""Render one frame with a logo, a title, and captions the way an export does, for the
comparison with the preview (frontend/e2e/branding.spec.ts).

Reads JSON from stdin: the fields of ``caption_frame.py``, with ``logo`` (``file``, ``size``,
``margin``, ``corner``, ``opacity``), ``title``, ``title_s``, and ``cuts``. The words are in the
time of the source and ``time`` in that of the clip. Writes a PNG to stdout.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from trendknip.pipeline import captions
from trendknip.pipeline.brand_layout import LogoLook
from trendknip.pipeline.branding import Branding, Logo, filters
from trendknip.pipeline.export import ExportRequest
from trendknip.pipeline.reframe.croppath import CropPath
from trendknip.pipeline.timeline import Cut, Timeline
from trendknip.pipeline.transcript import Word


def main() -> None:
    spec = json.load(sys.stdin)
    frame = spec["width"], spec["height"]
    cuts = [Cut(**cut) for cut in spec["cuts"]]
    request = ExportRequest(
        source=Path(),
        directory=Path(),
        name="",
        timeline=Timeline(0, 60, cuts),
        crop_path=CropPath(16, 9, []),
        words=[Word(**word) for word in spec["words"]],
        style=captions.get_style(spec["style"]),
    )
    words = request.captions
    style = captions.get_style(spec["style"])
    logo = None
    if wanted := spec["logo"]:
        png = Path(wanted["file"]).read_bytes()
        width, height = struct.unpack_from(">II", png, 16)
        look = LogoLook(width, height, wanted["size"], wanted["margin"], wanted["corner"])
        logo = Logo("x", look, wanted["opacity"], png)
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        fonts = captions.stage_fonts(folder)
        brand = filters(
            Branding(logo, spec["title"], spec["title_s"]),
            words,
            style,
            frame=frame,
            position=spec["position"],
            work_dir=folder,
            fonts=fonts,
        )
        captions.write_ass(
            folder / "captions.ass",
            words,
            style,
            width=frame[0],
            height=frame[1],
            position=spec["position"],
        )
        source = f"color=0x505050:size={frame[0]}x{frame[1]}:rate=25:duration=30"
        labels = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
        plain = f"{source},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,{labels}"
        back = "scale=in_color_matrix=bt709:in_range=tv,format=rgb24"
        subtitles = f"ass=filename=captions.ass:fontsdir={fonts}"
        graph = f"{plain}{brand},{subtitles},{back}[out]"
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-filter_complex", graph, "-map", "[out]"]
            + ["-ss", str(spec["time"]), "-frames:v", "1"]
            + ["-f", "image2pipe", "-c:v", "png", "-"],
            cwd=folder,
            check=True,
            capture_output=True,
        )
    sys.stdout.buffer.write(result.stdout)


if __name__ == "__main__":
    main()
