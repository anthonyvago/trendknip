"""Render one frame with captions the way an export does, for the comparison with
the preview (frontend/e2e/captions.spec.ts).

Reads ``{"style", "words": [{"text", "start", "end"}], "time", "position", "width", "height"}``
from stdin and writes a PNG to stdout. ``"clear"`` is ``{"faces", "title"}`` for captions that
keep out of the areas that apps cover.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from trendknip.pipeline import captions, safe_area
from trendknip.pipeline.transcript import Word


def main() -> None:
    spec = json.load(sys.stdin)
    width, height = spec["width"], spec["height"]
    words = [Word(**word) for word in spec["words"]]
    with tempfile.TemporaryDirectory() as folder:
        style = captions.get_style(spec["style"])
        if clear := spec.get("clear"):
            style = safe_area.clear_style(style, words, frame=(width, height), **clear)
        captions.write_ass(
            Path(folder) / "captions.ass",
            words,
            style,
            width=width,
            height=height,
            position=spec["position"],
        )
        # Relative names, because a path inside a filter would need escaping.
        (Path(folder) / "fonts").symlink_to(captions.FONT_DIR)
        frame = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi"]
            + ["-i", f"color=0x505050:size={width}x{height}:rate=50:duration=30"]
            + ["-vf", "ass=filename=captions.ass:fontsdir=fonts"]
            + ["-ss", str(spec["time"]), "-frames:v", "1"]
            + ["-f", "image2pipe", "-c:v", "png", "-"],
            cwd=folder,
            check=True,
            capture_output=True,
        )
    sys.stdout.buffer.write(frame.stdout)


if __name__ == "__main__":
    main()
