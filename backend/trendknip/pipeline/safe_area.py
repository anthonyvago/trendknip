"""Where the apps put their own buttons and texts, and where captions keep out of them.

The one place for these areas in the backend: the captions, the logo, and the title all
come here (SPECIFICATION.md, 8.2 and 8.5). ``frontend/src/features/editor/safeArea.ts``
holds the same rules for the preview; ``tests/data/safe_area.json`` holds both to the
same answers.
"""

from __future__ import annotations

from dataclasses import dataclass

from .captions import CaptionStyle, captions_area
from .transcript import Word


@dataclass(frozen=True)
class Safe:
    """Room to keep free along the edges, as fractions of the width and the height."""

    top: float
    bottom: float
    left: float
    right: float


#: Shorts, Reels, and TikTok over an upright video. Other shapes are not shown under buttons.
UPRIGHT = Safe(top=0.15, bottom=0.35, left=0.06, right=0.18)
PLAIN = Safe(top=0.0, bottom=0.0, left=0.0, right=0.0)

#: Between the captions and what they keep away from, as a fraction of the height. Also
#: covers the outline and the padding of a box.
GAP = 0.01
#: The same at the sides, as a fraction of the width.
SIDE_GAP = 0.02
#: Captions may touch this much of the height of a face: the lowest part of the chin.
CHIN = 0.1

#: The top and the bottom of the faces in a clip, as fractions of the frame.
Faces = tuple[float, float]


def safe_area(frame: tuple[int, int]) -> Safe:
    return UPRIGHT if frame[1] > frame[0] else PLAIN


def keeps_clear(style: CaptionStyle, frame: tuple[int, int]) -> bool:
    """Whether captions in this style move out of the way. An own style is left as it is."""
    return style.builtin and safe_area(frame) != PLAIN


def clear_style(
    style: CaptionStyle,
    words: list[Word],
    *,
    frame: tuple[int, int],
    faces: Faces | None = None,
    title: bool = False,
) -> CaptionStyle:
    """The style with a place and a width that no button covers.

    Just above the texts of the app. When that would cover the face, above the face if
    there is room, and if no title needs that place.
    """
    if not keeps_clear(style, frame):
        return style
    width, height = frame
    safe = safe_area(frame)
    low = safe.bottom + GAP
    # Both sides the same, so the text stays in the middle.
    margin = (safe.right + SIDE_GAP) * width / height
    style = style.model_copy(update={"position": low, "side_margin": margin})
    if faces is None or title:
        return style

    area = captions_area(words, style, frame=frame, position=None)
    if area is None:
        return style
    up = above_face(area.y / height, (area.y + area.height) / height, faces)
    return style.model_copy(update={"position": low + up})


def above_face(top: float, bottom: float, faces: Faces) -> float:
    """How far captions between these heights go up to leave the faces free.

    All are fractions of the frame, counted from the top. 0 when they are not in the way,
    or when there is no room above.
    """
    face_top, face_bottom = faces
    if top >= face_bottom - CHIN * (face_bottom - face_top) or bottom <= face_top:
        return 0.0
    up = bottom - (face_top - GAP)
    return up if top - up >= UPRIGHT.top else 0.0
