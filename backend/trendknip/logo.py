"""The logo of the user: checking the file, and keeping a copy that is safe to draw.

The file can come from anywhere, so nothing but its picture gets through. Its size is
read before anything is unpacked, every other part of the file is dropped, and the
picture is written anew.
"""

from __future__ import annotations

import hashlib
import logging
import re
import struct
import subprocess
import tempfile
import zlib
from functools import lru_cache
from pathlib import Path

from . import config, files, paths
from .config import LogoFile
from .pipeline import ffmpeg

log = logging.getLogger(__name__)

SUFFIX = ".png"
MAX_BYTES = 10_000_000
MAX_SIDE = 8192
MAX_PIXELS = 25_000_000
#: The longest side of the copy. More than any logo in a clip needs.
KEPT_SIDE = 1080
TIMEOUT_S = 30

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
#: What the picture itself needs. Others can hold texts, profiles, or an animation.
_KEPT_CHUNKS = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")
#: Per kind of colour: how many values a pixel has, and how many bits each may have.
_COLOURS = {
    0: (1, (1, 2, 4, 8, 16)),
    2: (3, (8, 16)),
    3: (1, (1, 2, 4, 8)),
    4: (2, (8, 16)),
    6: (4, (8, 16)),
}
#: How much is unpacked at a time.
_PIECE = 1 << 16
_ID = re.compile(r"[0-9a-f]{32}")


class BadLogo(ValueError):
    """``code`` is explained in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def file_of(logo_id: str) -> Path | None:
    if not _ID.fullmatch(logo_id):
        return None
    file = paths.root() / "logo" / f"{logo_id}{SUFFIX}"
    return file if file.is_file() else None


@lru_cache(maxsize=2)
def _content(file: Path) -> bytes:
    return file.read_bytes()


def read(logo_id: str) -> bytes | None:
    """The picture. Kept in memory, because every clip in a list asks for it."""
    file = file_of(logo_id)
    try:
        return _content(file) if file else None
    except OSError:
        return None


def store(source: Path) -> LogoFile:
    """Copy the picture into the data folder and use it from now on."""
    with source.open("rb") as handle:
        content = handle.read(MAX_BYTES + 1)
    png, width, height = _redraw(_only_picture(content))
    logo = LogoFile(id=hashlib.sha256(png).hexdigest()[:32], width=width, height=height)

    folder = paths.root() / "logo"
    with files.atomic_path(folder / f"{logo.id}{SUFFIX}") as temporary:
        temporary.write_bytes(png)
    _use(logo)
    return logo


def remove() -> None:
    _use(None)


def _use(logo: LogoFile | None) -> None:
    def change(settings: config.Settings) -> config.Settings:
        settings.branding.logo = logo
        return settings

    config.update(change)
    # An export that is waiting already has the picture in memory.
    for file in (paths.root() / "logo").glob(f"*{SUFFIX}"):
        if logo is None or file.stem != logo.id:
            file.unlink(missing_ok=True)


def _only_picture(content: bytes) -> bytes:
    if len(content) > MAX_BYTES:
        raise BadLogo("logo_too_large", "The file is too large.")
    if not content.startswith(_SIGNATURE):
        raise BadLogo("logo_not_png", "This is not a PNG file.")

    kept = [_SIGNATURE]
    at = len(_SIGNATURE)
    names: list[bytes] = []
    packed = bytearray()
    while at + 12 <= len(content) and (not names or names[-1] != b"IEND"):
        length, name = struct.unpack_from(">I4s", content, at)
        data = content[at + 8 : at + 8 + length]
        end = at + 12 + length
        if end > len(content) or zlib.crc32(name + data) != int.from_bytes(content[end - 4 : end]):
            raise _damaged()
        if not names:
            unpacked_size = _check_header(name, data)
        names.append(name)
        if name in _KEPT_CHUNKS:
            kept.append(content[at:end])
        if name == b"IDAT":
            packed += data
        at = end
    if not names or names[-1] != b"IEND" or names.count(b"IHDR") != 1:
        raise _damaged()
    _check_packed(bytes(packed), unpacked_size)
    return b"".join(kept)


def _check_header(name: bytes, data: bytes) -> int:
    """Look at the size before anything is unpacked. Returns the least size after it."""
    if name != b"IHDR" or len(data) != 13:
        raise _damaged()
    width, height, depth, colour = struct.unpack_from(">IIBB", data)
    channels, depths = _COLOURS.get(colour, (0, ()))
    if depth not in depths or not width or not height:
        raise _damaged()
    if max(width, height) > MAX_SIDE or width * height > MAX_PIXELS:
        raise BadLogo("logo_too_large", "The picture has too many pixels.")
    return int(height * (1 + (width * depth * channels + 7) // 8))


def _check_packed(packed: bytes, expected: int) -> None:
    """The decoder of ffmpeg shows half of a cut-off picture. Refuse those instead.

    Only counts, a piece at a time, and stops at what the header promises. So neither a
    small file nor a large picture can fill the memory.
    """
    # An interlaced picture has more rows, each with a byte of its own.
    unpacker = zlib.decompressobj()
    size = 0
    try:
        for at in range(0, len(packed), _PIECE):
            piece = packed[at : at + _PIECE]
            while unpacked := unpacker.decompress(piece, _PIECE):
                size += len(unpacked)
                if size >= expected:
                    return
                piece = unpacker.unconsumed_tail
    except zlib.error as exc:
        raise _damaged() from exc
    raise _damaged()


def _redraw(png: bytes) -> tuple[bytes, int, int]:
    # Averaged over an edge, the colour of clear pixels would show.
    graph = (
        "format=gbrap,premultiply=inplace=1,"
        f"scale='min(iw,{KEPT_SIDE})':'min(ih,{KEPT_SIDE})':flags=area"
        ":force_original_aspect_ratio=decrease,unpremultiply=inplace=1,format=rgba"
    )
    with tempfile.TemporaryDirectory(prefix="trendknip-") as folder:
        (Path(folder) / "in.png").write_bytes(png)
        command = [
            *(ffmpeg.ffmpeg_path(), "-v", "error", "-xerror", "-err_detect", "explode", "-y"),
            *("-f", "png_pipe", "-protocol_whitelist", "file", "-i", "in.png", "-frames:v", "1"),
            *("-vf", graph),
            *("-map_metadata", "-1", "-c:v", "png", "-f", "image2", "out.png"),
        ]
        try:
            subprocess.run(
                command,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
                timeout=TIMEOUT_S,
            )
            result = (Path(folder) / "out.png").read_bytes()
        except (subprocess.SubprocessError, OSError) as exc:
            raise _damaged() from exc
    width, height = struct.unpack_from(">II", result, 16)
    return result, width, height


def _damaged() -> BadLogo:
    return BadLogo("logo_damaged", "The PNG file is damaged.")
