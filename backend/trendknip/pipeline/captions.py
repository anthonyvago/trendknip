"""Caption generation: word timings to burned-in ASS subtitles.

The interface draws the same captions in CSS, from the same style. The geometry both
sides follow is described at ``CaptionStyle`` in docs/API.md.

Per-word animation is done by emitting one event per word, each showing the whole
caption group with the active word changed. That is how libass does word
highlighting, and why there are about as many events as words.
"""

from __future__ import annotations

import re
import shutil
import struct
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
from typing import Literal

import pysubs2
from pydantic import BaseModel, Field, computed_field

from ..customise.styles import styles as user_styles
from .transcript import Word

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

#: Words are grouped into caption events; more than this is hard to read at a
#: glance on a phone.
DEFAULT_MAX_WORDS = 4
#: A pause longer than this ends a caption group regardless of word count.
DEFAULT_MAX_GAP_S = 0.4

#: Outline and shadow widths are pixels at this frame height.
REFERENCE_HEIGHT = 1920
#: Space left and right of the text, as a fraction of the frame height.
SIDE_MARGIN = 0.03
#: Space around the text inside a box, as a fraction of the font size.
BOX_PADDING = 0.12

_HEX = r"^#[0-9A-Fa-f]{6}$"


class CaptionBox(BaseModel):
    color: str = Field(pattern=_HEX)
    opacity: float = Field(ge=0, le=1)


class CaptionStyle(BaseModel):
    """How captions look. The fields are explained in docs/API.md."""

    id: str
    name: str
    builtin: bool = False
    font: Literal["Anton", "Inter", "Archivo"] = "Anton"
    size: float = Field(default=0.058, gt=0, le=0.5)
    primary: str = Field(default="#FFFFFF", pattern=_HEX)
    accent: str | None = Field(default="#FFE500", pattern=_HEX)
    outline: str = Field(default="#000000", pattern=_HEX)
    outline_width: float = Field(default=4.0, ge=0)
    shadow: float = Field(default=0.0, ge=0)
    bold: bool = False
    all_caps: bool = True
    position: float = Field(default=0.24, ge=0, le=1)
    words_per_line: int = Field(default=DEFAULT_MAX_WORDS, ge=1)
    animation: Literal["none", "scale", "karaoke"] = "scale"
    scale_percent: int = Field(default=118, ge=100)
    box: CaptionBox | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def css_font_scale(self) -> float:
        return css_font_scale(self.font)


@lru_cache
def css_font_scale(font: str) -> float:
    """Em size divided by libass font size.

    CSS makes the em square as large as the font size. libass, like Windows, makes
    the ascent plus descent from the OS/2 table that large.
    """
    data = (FONT_DIR / f"{font}-Regular.ttf").read_bytes()
    tables = {}
    for index in range(struct.unpack_from(">H", data, 4)[0]):
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + index * 16)
        tables[tag] = offset
    (units_per_em,) = struct.unpack_from(">H", data, tables[b"head"] + 18)
    ascent, descent = struct.unpack_from(">HH", data, tables[b"OS/2"] + 74)
    return round(units_per_em / (ascent + descent), 6)


PRESETS: dict[str, CaptionStyle] = {
    style.id: style
    for style in (
        # White with a heavy outline; the spoken word grows and turns yellow.
        CaptionStyle(id="bold_pop", name="Bold Pop", builtin=True, size=0.062, outline_width=5),
        # Words fill with colour as they are spoken.
        CaptionStyle(
            id="karaoke_fill",
            name="Karaoke Fill",
            builtin=True,
            accent="#31E981",
            animation="karaoke",
            words_per_line=5,
        ),
        # A quiet lower third for talks.
        CaptionStyle(
            id="clean_lower",
            name="Clean Lower",
            builtin=True,
            font="Inter",
            size=0.034,
            accent=None,
            outline_width=2,
            shadow=1,
            all_caps=False,
            position=0.10,
            animation="none",
            words_per_line=8,
        ),
        # Text on a block, readable on any footage. The spoken word only changes
        # colour, because a growing word would make the block wobble.
        CaptionStyle(
            id="boxed",
            name="Boxed",
            builtin=True,
            size=0.052,
            accent="#FF4D4D",
            outline_width=0,
            scale_percent=100,
            box=CaptionBox(color="#000000", opacity=0.88),
        ),
    )
}


DEFAULT_STYLE = "bold_pop"

#: Start of the ids of styles the user made.
USER_PREFIX = "user-"


class UnknownStyle(ValueError):
    """There is no caption style with this id."""


def list_styles() -> list[CaptionStyle]:
    """The built-in styles, then those of the user."""
    return [*PRESETS.values(), *(CaptionStyle.model_validate(style) for style in user_styles.all())]


def get_style(style_id: str) -> CaptionStyle:
    """The single way to look up a style.

    A style the user removed gives the default one, so its clips can still be exported.
    """
    if style_id.startswith(USER_PREFIX):
        own = user_styles.get(style_id)
        return CaptionStyle.model_validate(own) if own else PRESETS[DEFAULT_STYLE]
    style = PRESETS.get(style_id)
    if style is None:
        raise UnknownStyle(f"Unknown caption style {style_id!r}.")
    return style


# --------------------------------------------------------------------------
# Grouping
# --------------------------------------------------------------------------


@dataclass
class CaptionGroup:
    words: list[Word] = field(default_factory=list)

    @property
    def start(self) -> float:
        return self.words[0].start if self.words else 0.0

    @property
    def end(self) -> float:
        return self.words[-1].end if self.words else 0.0

    @property
    def text(self) -> str:
        return " ".join(w.text.strip() for w in self.words)


def group_words(
    words: list[Word],
    *,
    max_words: int = DEFAULT_MAX_WORDS,
    max_gap_s: float = DEFAULT_MAX_GAP_S,
) -> list[CaptionGroup]:
    """Split words into caption-sized groups.

    Breaks on three signals, in priority order: sentence-ending punctuation, a
    pause longer than ``max_gap_s``, and the word-count ceiling. Punctuation
    first means a caption rarely spans two sentences, which reads badly even
    when the timing is correct.
    """
    groups: list[CaptionGroup] = []
    current: list[Word] = []

    for index, word in enumerate(words):
        if current:
            gap = word.start - current[-1].end
            if gap > max_gap_s or len(current) >= max_words:
                groups.append(CaptionGroup(words=current))
                current = []

        current.append(word)

        is_last = index == len(words) - 1
        if word.ends_sentence and not is_last:
            groups.append(CaptionGroup(words=current))
            current = []

    if current:
        groups.append(CaptionGroup(words=current))

    return [g for g in groups if g.words]


# --------------------------------------------------------------------------
# ASS generation
# --------------------------------------------------------------------------

STYLE_NAME = "TrendKnip"

#: Breaks up a backslash and the letter after it, without showing anything.
WORD_JOINER = "\u2060"

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")


def clean_text(text: str) -> str:
    """One line without control characters, which could end a line in a subtitle file."""
    return " ".join(_CONTROL.sub(" ", text).split())


def escape_ass(text: str) -> str:
    """Make sure a word is shown as it is and never read as an ASS override tag."""
    return (
        clean_text(text).replace("\\", "\\" + WORD_JOINER).replace("{", "\\{").replace("}", "\\}")
    )


def _colour(value: str, *, opacity: float = 1.0) -> pysubs2.Color:
    r, g, b = _rgb(value)
    return pysubs2.Color(r, g, b, round((1 - opacity) * 255))


def _rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def build_ass(
    words: list[Word],
    style: CaptionStyle,
    *,
    width: int,
    height: int,
    time_offset_s: float = 0.0,
    position: float | None = None,
) -> pysubs2.SSAFile:
    """Build the captions of one clip.

    ``time_offset_s`` is subtracted from every timestamp, so absolute transcript times
    become clip-relative ones. ``position`` replaces the position of the style.

    Preconditions:
        words are in chronological order and carry start/end timings.
    """
    subs = pysubs2.SSAFile()
    subs.info["PlayResX"] = str(width)
    subs.info["PlayResY"] = str(height)
    subs.info["ScaledBorderAndShadow"] = "yes"
    subs.info["WrapStyle"] = "0"
    subs.styles[STYLE_NAME] = _build_ass_style(
        style, height=height, position=style.position if position is None else position
    )

    for group in group_words(_without_overlap(words), max_words=style.words_per_line):
        if style.animation == "karaoke":
            subs.events.append(_karaoke_event(group, style, time_offset_s))
        elif style.animation == "scale":
            subs.events.extend(_per_word_events(group, style, time_offset_s))
        else:
            subs.events.append(_static_event(group, style, time_offset_s))
    return subs


def _without_overlap(words: list[Word]) -> list[Word]:
    """End each word before the next one starts: libass would stack two captions."""
    return [
        replace(word, end=min(word.end, following.start)) if following else word
        for word, following in zip_longest(words, words[1:])
    ]


def _build_ass_style(style: CaptionStyle, *, height: int, position: float) -> pysubs2.SSAStyle:
    scale = height / REFERENCE_HEIGHT
    font_size = height * style.size
    ass = pysubs2.SSAStyle()
    ass.fontname = style.font
    ass.fontsize = round(font_size, 2)
    ass.primarycolor = _colour(style.primary)
    if style.animation == "karaoke":
        # ASS shows the secondary colour until a word is spoken, then the primary.
        ass.primarycolor = _colour(style.accent or style.primary)
        ass.secondarycolor = _colour(style.primary)
    ass.outlinecolor = _colour(style.outline)
    ass.bold = style.bold
    ass.outline = style.outline_width * scale
    if style.box:
        # Style 4 is one block behind the whole caption, with the shadow as padding.
        # Style 3 draws a block per word, and those overlap visibly.
        ass.borderstyle = 4
        ass.backcolor = _colour(style.box.color, opacity=style.box.opacity)
        ass.shadow = round(font_size * BOX_PADDING, 2)
    else:
        ass.borderstyle = 1
        ass.backcolor = _colour("#000000", opacity=0.5)
        ass.shadow = style.shadow * scale
    ass.alignment = pysubs2.Alignment.BOTTOM_CENTER
    ass.marginv = round(height * position)
    ass.marginl = ass.marginr = round(height * SIDE_MARGIN)
    return ass


def _text_of(word: Word, style: CaptionStyle) -> str:
    return escape_ass(word.text.upper() if style.all_caps else word.text)


def _event(start_s: float, end_s: float, text: str, offset: float) -> pysubs2.SSAEvent:
    return pysubs2.SSAEvent(
        start=pysubs2.make_time(s=max(0.0, start_s - offset)),
        end=pysubs2.make_time(s=max(0.0, end_s - offset)),
        text=text,
        style=STYLE_NAME,
    )


def _static_event(group: CaptionGroup, style: CaptionStyle, offset: float) -> pysubs2.SSAEvent:
    text = " ".join(_text_of(w, style) for w in group.words)
    return _event(group.start, group.end, text, offset)


def _karaoke_event(group: CaptionGroup, style: CaptionStyle, offset: float) -> pysubs2.SSAEvent:
    r"""Build a line with ``\kf`` tags: each word fills over its own duration, in centiseconds."""
    parts: list[str] = []
    for index, word in enumerate(group.words):
        # Up to the start of the next word, so the fill stays in step with the audio.
        last = index + 1 == len(group.words)
        end = word.end if last else group.words[index + 1].start
        duration_cs = max(
            1, round((end - group.start) * 100) - round((word.start - group.start) * 100)
        )
        parts.append(f"{{\\kf{duration_cs}}}{_text_of(word, style)}")
    return _event(group.start, group.end, " ".join(parts), offset)


def _per_word_events(
    group: CaptionGroup, style: CaptionStyle, offset: float
) -> list[pysubs2.SSAEvent]:
    r, g, b = _rgb(style.accent or style.primary)
    emphasis = f"\\c&H{b:02X}{g:02X}{r:02X}&\\fscx{style.scale_percent}\\fscy{style.scale_percent}"
    texts = [_text_of(word, style) for word in group.words]
    events: list[pysubs2.SSAEvent] = []

    for active, word in enumerate(group.words):
        rendered = [
            f"{{{emphasis}}}{text}{{\\r}}" if index == active else text
            for index, text in enumerate(texts)
        ]
        # Until the next word starts, so the caption does not blink in between.
        last = active + 1 == len(group.words)
        end = group.end if last else group.words[active + 1].start
        events.append(_event(word.start, end, " ".join(rendered), offset))
    return events


def write_ass(
    path: Path,
    words: list[Word],
    style: CaptionStyle,
    *,
    width: int,
    height: int,
    time_offset_s: float = 0.0,
    position: float | None = None,
) -> Path:
    """Render captions to an .ass file and return its path."""
    subs = build_ass(
        words, style, width=width, height=height, time_offset_s=time_offset_s, position=position
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    subs.save(str(path), encoding="utf-8")
    return path


def write_srt(path: Path, words: list[Word], *, time_offset_s: float = 0.0) -> Path:
    """Write a plain .srt next to the clip, for platforms that take one with an upload.

    Written by hand because pysubs2 would read ``{...}`` in a word as an ASS tag.
    """

    def stamp(seconds: float) -> str:
        total = round(max(0.0, seconds - time_offset_s) * 1000)
        minutes, ms = divmod(total, 60_000)
        return f"{minutes // 60:02}:{minutes % 60:02}:{ms // 1000:02},{ms % 1000:03}"

    blocks = [
        f"{number}\n{stamp(group.start)} --> {stamp(group.end)}\n{clean_text(group.text)}\n"
        for number, group in enumerate(group_words(words, max_words=8), start=1)
    ]
    path.write_text("\n".join(blocks), encoding="utf-8")
    return path


def stage_fonts(folder: Path) -> str:
    """Copy the fonts to a subfolder of ``folder`` and return its bare name."""
    target = folder / "fonts"
    target.mkdir(exist_ok=True)
    for font in FONT_DIR.glob("*.ttf"):
        shutil.copyfile(font, target / font.name)
    return target.name
