"""Draws the logo and the title over a clip.

The title is drawn like a caption without animation, by the same code. Both go in before
the captions, which stay on top.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .. import files
from . import captions
from .brand_layout import LogoLook, TitleLook, place_logo, place_title
from .caption_layout import SIDE_MARGIN, font_metrics
from .captions import REFERENCE_HEIGHT, CaptionStyle
from .transcript import Word

#: How long a title stays that only belongs to the start of a clip.
TITLE_START_S = 4.0


@dataclass(frozen=True)
class Logo:
    #: Name of the file, which follows from its content.
    id: str
    look: LogoLook
    opacity: float
    #: A PNG made by ``trendknip.logo``.
    png: bytes


@dataclass(frozen=True)
class Branding:
    logo: Logo | None = None
    title: str = ""
    #: None for the whole clip.
    title_s: float | None = None

    @property
    def is_empty(self) -> bool:
        return self.logo is None and not self.title


def filters(
    branding: Branding,
    words: list[Word],
    style: CaptionStyle,
    *,
    frame: tuple[int, int],
    position: float | None,
    work_dir: Path,
    fonts: str,
) -> str:
    """The part of the filtergraph that draws them, to put right behind a chain.

    Writes the files it needs in ``work_dir``, so the graph only holds bare names.
    """
    if branding.is_empty:
        return ""
    area = captions.captions_area(words, style, frame=frame, position=position)
    graph = ""
    box = place_logo(branding.logo.look, frame, area) if branding.logo else None
    if branding.logo and box:
        (work_dir / "logo.png").write_bytes(branding.logo.png)
        graph += (
            "[plain];\n"
            # Averaged over the edge of the logo, the colour of clear pixels would show.
            "movie=filename=logo.png,format=gbrap,premultiply=inplace=1,"
            f"scale={box.width:.0f}:{box.height:.0f}:flags=area,unpremultiply=inplace=1,"
            "scale=out_color_matrix=bt709:out_range=tv,format=yuva444p,"
            f"lut=a=val*{branding.logo.opacity:.4f}[logo];\n"
            f"[plain][logo]overlay={box.x:.0f}:{box.y:.0f}:format=yuv420"
        )
    if branding.title and _write_title(branding, style, frame, area, box, work_dir / "title.ass"):
        graph += f",ass=filename=title.ass:fontsdir={fonts}"
    return graph


def _write_title(
    branding: Branding,
    style: CaptionStyle,
    frame: tuple[int, int],
    area: captions.Box | None,
    logo: captions.Box | None,
    file: Path,
) -> bool:
    text = captions.clean_text(branding.title)
    place = place_title(
        TitleLook(
            text=text.upper() if style.all_caps else text,
            metrics=font_metrics(style.font, style.bold),
            size=style.size,
            edge=style.outline_width * frame[1] / REFERENCE_HEIGHT,
        ),
        frame,
        area,
        logo,
    )
    if place is None:
        return False
    # ASS cannot count further than ten hours.
    end = branding.title_s or 9 * 60 * 60
    subs = captions.build_still(
        place.words,
        style.model_copy(update={"size": place.size, "side_margin": SIDE_MARGIN}),
        frame=frame,
        position=place.position,
        end_s=end,
    )
    files.write_text(file, subs.to_string("ass"))
    return True
