"""Names for exported files that work on macOS and on Windows."""

from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Mapping
from pathlib import Path

#: Not allowed in a name on Windows, and partly not on macOS.
_SEPARATORS = re.compile(r"[/\\:|]")
_FORBIDDEN = re.compile(r'[<>"?*]')
_LINE_BREAKS = ("Cc", "Zl", "Zp")
#: Format characters (such as text direction), surrogates, private use, unassigned.
_INVISIBLE = ("Cf", "Cs", "Co", "Cn")

#: Windows treats these as devices, with any extension.
_RESERVED = re.compile(r"(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9¹²³])(\..*)?", re.I)

#: Windows programs often stop at a path of 260 characters.
MAX_PATH = 250
MAX_STEM = 100
#: File systems count bytes on macOS and Linux: at most 255, with room for a suffix.
MAX_STEM_BYTES = 200

_PLACEHOLDER = re.compile(r"\{(title|rank|ratio|date|project)\}")


def safe_stem(text: str, *, max_length: int = MAX_STEM) -> str:
    """Turn any text into a file name without extension. Readable text stays as it is."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(
        " " if unicodedata.category(c) in _LINE_BREAKS else c
        for c in text
        if unicodedata.category(c) not in _INVISIBLE
    )
    text = " ".join(_FORBIDDEN.sub("", _SEPARATORS.sub(" ", text)).split())
    text = text[:max_length].encode("utf-8")[:MAX_STEM_BYTES].decode("utf-8", errors="ignore")
    # Leading dots hide a file on macOS; Windows drops dots and spaces at the end.
    text = text.strip(" .")
    if _RESERVED.fullmatch(text):
        text = f"_{text}"
    return text or "clip"


def fill_pattern(pattern: str, values: Mapping[str, str]) -> str:
    """Replace the known placeholders. Other braces stay as they are."""
    return _PLACEHOLDER.sub(lambda match: values[match[1]], pattern)


def free_path(directory: Path, stem: str, suffixes: tuple[str, ...]) -> Path:
    """A path with the first suffix where no file with any of the suffixes exists.

    Adds " (2)", " (3)", and so on. Never returns the path of an existing file.
    """
    room = max(20, MAX_PATH - len(str(directory)) - len(" (999)") - max(map(len, suffixes)))
    stem = safe_stem(stem, max_length=min(MAX_STEM, room))
    number = 1
    while True:
        name = stem if number == 1 else f"{stem} ({number})"
        candidates = [directory / f"{name}{suffix}" for suffix in suffixes]
        if not any(os.path.lexists(candidate) for candidate in candidates):
            return candidates[0]
        number += 1
