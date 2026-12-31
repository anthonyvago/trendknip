"""Caption generation: word timings to burned-in ASS subtitles.

The interface draws the same captions from the same style; ``caption_layout`` says where
everything goes. libass only draws: every line is an event of its own at a fixed place,
so libass never breaks or moves a line itself.

Per-word animation is done by emitting the lines again for every word, with the active
word changed. That is how libass does word highlighting, and why there are more events
than words.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field, replace
from itertools import zip_longest
from pathlib import Path
from typing import Literal

import pysubs2
from pydantic import BaseModel, Field, computed_field

from ..customise.styles import styles as user_styles
from .caption_layout import (
    BOX_PADDING,
    FONT_DIR,
    SIDE_MARGIN,
    Box,
    Layout,
    Line,
    font_metrics,
    is_right_to_left,
    lay_out,
)
from .transcript import Word

#: Words are grouped into caption events; more than this is hard to read at a
#: glance on a phone.
DEFAULT_MAX_WORDS = 4
#: A pause longer than this ends a caption group regardless of word count.
DEFAULT_MAX_GAP_S = 0.4

#: Outline and shadow widths are pixels at this frame height.
REFERENCE_HEIGHT = 1920
#: Whisper often gives a short word no length. Nobody can read a caption that short.
MIN_CAPTION_S = 0.3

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
    #: Free on both sides, as a fraction of the height. Not a choice of the user, and not
    #: part of a style that is saved: ``safe_area`` fills it in for one clip.
    side_margin: float = Field(default=SIDE_MARGIN, exclude=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def css_font_scale(self) -> float:
        return css_font_scale(self.font)


def css_font_scale(font: str) -> float:
    """Em size divided by libass font size.

    CSS makes the em square as large as the font size. libass, like Windows, makes
    the ascent plus descent from the OS/2 table that large.
    """
    metrics = font_metrics(font)
    return round(1 / metrics.line_height, 6)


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

    Breaks on four signals, in priority order: sentence-ending punctuation, another
    speaker, a pause longer than ``max_gap_s``, and the word-count ceiling. Punctuation
    first means a caption rarely spans two sentences, which reads badly even
    when the timing is correct.
    """
    groups: list[CaptionGroup] = []
    current: list[Word] = []

    for index, word in enumerate(words):
        if current:
            gap = word.start - current[-1].end
            changed = word.speaker != current[-1].speaker
            if changed or gap > max_gap_s or len(current) >= max_words:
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

#: Also the characters that turn the direction of all text after them.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]+")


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
    subs = _empty_file(style, width=width, height=height)
    for group in caption_groups(words, max_words=style.words_per_line):
        subs.events += _caption_events(
            group,
            style,
            frame=(width, height),
            position=style.position if position is None else position,
            offset=time_offset_s,
        )
    return subs


def build_still(
    texts: list[str], style: CaptionStyle, *, frame: tuple[int, int], position: float, end_s: float
) -> pysubs2.SSAFile:
    """One text that does not move, from the start of the clip, in the look of the captions."""
    style = style.model_copy(update={"animation": "none"})
    subs = _empty_file(style, width=frame[0], height=frame[1])
    group = CaptionGroup([Word(text, 0.0, end_s) for text in texts])
    subs.events = _caption_events(group, style, frame=frame, position=position, offset=0)
    return subs


def captions_area(
    words: list[Word], style: CaptionStyle, *, frame: tuple[int, int], position: float | None
) -> Box | None:
    """The part of the picture that the captions of a clip use, outline included."""
    boxes = []
    for group in caption_groups(words, max_words=style.words_per_line):
        layout = _lay_out(
            _shown_texts(group, style),
            style,
            frame=frame,
            position=style.position if position is None else position,
        )
        extra = max(0.0, _edge(style, frame) - BOX_PADDING * layout.line_height)
        box = layout.box
        boxes.append(
            (box.x - extra, box.y - extra, box.x + box.width + extra, box.y + box.height + extra)
        )
    if not boxes:
        return None
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return Box(left, top, max(b[2] for b in boxes) - left, max(b[3] for b in boxes) - top)


def _empty_file(style: CaptionStyle, *, width: int, height: int) -> pysubs2.SSAFile:
    subs = pysubs2.SSAFile()
    subs.info["PlayResX"] = str(width)
    subs.info["PlayResY"] = str(height)
    subs.info["ScaledBorderAndShadow"] = "yes"
    subs.info["WrapStyle"] = "2"
    # Colours as written, instead of as the BT.601 that old subtitle files assume.
    subs.info["YCbCr Matrix"] = "None"
    subs.styles[STYLE_NAME] = _build_ass_style(style, height=height)
    return subs


def caption_groups(words: list[Word], *, max_words: int) -> list[CaptionGroup]:
    """Group the words and make sure that every caption can be read."""
    groups = group_words(_without_overlap(words), max_words=max_words)
    for group, following in zip_longest(groups, groups[1:]):
        last = group.words[-1]
        end = max(last.end, group.start + MIN_CAPTION_S, last.start + MIN_CAPTION_S)
        if following:
            end = max(last.end, min(end, following.start))
        group.words[-1] = replace(last, end=end)
    return groups


def _without_overlap(words: list[Word]) -> list[Word]:
    """End each word before the next one starts: libass would stack two captions."""
    return [
        replace(word, end=min(word.end, following.start)) if following else word
        for word, following in zip_longest(words, words[1:])
    ]


def _build_ass_style(style: CaptionStyle, *, height: int) -> pysubs2.SSAStyle:
    scale = height / REFERENCE_HEIGHT
    ass = pysubs2.SSAStyle()
    ass.fontname = style.font
    ass.fontsize = height * style.size
    ass.primarycolor = _colour(style.primary)
    if style.animation == "karaoke":
        # ASS shows the secondary colour until a word is spoken, then the primary.
        ass.primarycolor = _colour(style.accent or style.primary)
        ass.secondarycolor = _colour(style.primary)
    ass.outlinecolor = _colour(style.outline)
    ass.backcolor = _colour("#000000", opacity=0.5)
    # Anton has one weight; libass would make up a bolder one.
    ass.bold = style.bold and style.font != "Anton"
    ass.borderstyle = 1
    ass.outline = style.outline_width * scale
    ass.shadow = 0 if style.box else style.shadow * scale
    ass.alignment = pysubs2.Alignment.BOTTOM_CENTER
    ass.marginl = ass.marginr = ass.marginv = 0
    return ass


def _event(start_s: float, end_s: float, text: str, offset: float) -> pysubs2.SSAEvent:
    return pysubs2.SSAEvent(
        start=pysubs2.make_time(s=max(0.0, start_s - offset)),
        end=pysubs2.make_time(s=max(0.0, end_s - offset)),
        text=text,
        style=STYLE_NAME,
        layer=1,
    )


def _shown_texts(group: CaptionGroup, style: CaptionStyle) -> list[str]:
    texts = [clean_text(word.text) for word in group.words]
    return [text.upper() for text in texts] if style.all_caps else texts


def _is_still(texts: list[str], style: CaptionStyle) -> bool:
    # Effects per word would put the words of these scripts in the wrong order.
    return style.animation == "none" or is_right_to_left("".join(texts))


def _edge(style: CaptionStyle, frame: tuple[int, int]) -> float:
    return style.outline_width * frame[1] / REFERENCE_HEIGHT


def _lay_out(
    texts: list[str], style: CaptionStyle, *, frame: tuple[int, int], position: float
) -> Layout:
    grows = style.animation == "scale" and not _is_still(texts, style)
    return lay_out(
        texts,
        font_metrics(style.font, style.bold),
        frame=frame,
        size=style.size,
        position=position,
        grow=style.scale_percent / 100 if grows else 1.0,
        edge=_edge(style, frame),
        side_margin=style.side_margin,
    )


def _caption_events(
    group: CaptionGroup,
    style: CaptionStyle,
    *,
    frame: tuple[int, int],
    position: float,
    offset: float,
) -> list[pysubs2.SSAEvent]:
    texts = _shown_texts(group, style)
    still = _is_still(texts, style)
    grow = style.scale_percent / 100
    metrics = font_metrics(style.font, style.bold)
    layout = _lay_out(texts, style, frame=frame, position=position)

    def place(line: Line, *, scale: float = 1.0) -> str:
        # libass puts the bottom of the largest text at this height, so its baseline
        # would move up with a larger word.
        share = metrics.descent / metrics.line_height
        y = line.baseline + share * layout.line_height * scale
        return rf"\pos({frame[0] / 2:.2f},{y:.2f})\fs{layout.line_height:.2f}"

    events = [_box_event(group, style, layout, offset)] if style.box else []
    if still:
        colour = rf"\c{_tag_colour(style.primary)}" if style.animation == "karaoke" else ""
        for line in layout.lines:
            text = " ".join(escape_ass(piece.text) for piece in line.pieces)
            # -1 lets the text decide in which direction it runs.
            events.append(
                _event(group.start, group.end, f"{{{place(line)}\\fe-1{colour}}}{text}", offset)
            )
    elif style.animation == "karaoke":
        for line in layout.lines:
            text = f"{{{place(line)}}}{_karaoke_text(group, line)}"
            events.append(_event(group.start, group.end, text, offset))
    else:
        for active, (start, end) in enumerate(_turns(group)):
            for line in layout.lines:
                scale = grow if any(piece.word == active for piece in line.pieces) else 1.0
                text = f"{{{place(line, scale=scale)}}}{_emphasised_text(line, style, active)}"
                events.append(_event(start, end, text, offset))
    return [event for event in events if event.end > event.start]


def _turns(group: CaptionGroup) -> list[tuple[float, float]]:
    """From when until when each word is the spoken one: until the next word starts."""
    starts = [word.start for word in group.words]
    return list(zip(starts, [*starts[1:], group.end], strict=True))


def _box_event(
    group: CaptionGroup, style: CaptionStyle, layout: Layout, offset: float
) -> pysubs2.SSAEvent:
    """One block behind all lines. Drawn, because libass would make a block per line."""
    assert style.box is not None
    box = layout.box
    width, height = round(box.width), round(box.height)
    alpha = round((1 - style.box.opacity) * 255)
    tags = (
        rf"\an7\pos({box.x:.2f},{box.y:.2f})\bord0\shad0"
        rf"\1c{_tag_colour(style.box.color)}\1a&H{alpha:02X}&\p1"
    )
    shape = f"m 0 0 l {width} 0 {width} {height} 0 {height}"
    event = _event(group.start, group.end, f"{{{tags}}}{shape}", offset)
    event.layer = 0
    return event


def _tag_colour(value: str) -> str:
    r, g, b = _rgb(value)
    return f"&H{b:02X}{g:02X}{r:02X}&"


def _karaoke_text(group: CaptionGroup, line: Line) -> str:
    r"""A line with ``\kf`` tags, which fill each piece over its own time in centiseconds."""
    turns = _turns(group)
    parts: list[str] = []
    done = 0
    for piece in line.pieces:
        start, end = turns[piece.word]
        begin = round((start + (end - start) * piece.start - group.start) * 100)
        finish = round((start + (end - start) * piece.end - group.start) * 100)
        # The wait for earlier lines, and rounding, in a tag without text.
        parts.append(rf"{{\k{begin - done}\kf{finish - begin}}}{escape_ass(piece.text)}")
        done = finish
    return " ".join(parts)


def _emphasised_text(line: Line, style: CaptionStyle, active: int) -> str:
    size = style.scale_percent
    colour = _tag_colour(style.accent or style.primary)
    start = rf"{{\c{colour}\fscx{size}\fscy{size}}}"
    stop = rf"{{\c{_tag_colour(style.primary)}\fscx100\fscy100}}"
    return " ".join(
        f"{start}{escape_ass(piece.text)}{stop}" if piece.word == active else escape_ass(piece.text)
        for piece in line.pieces
    )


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
        for number, group in enumerate(caption_groups(words, max_words=8), start=1)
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
