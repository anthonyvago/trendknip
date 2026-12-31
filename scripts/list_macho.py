"""List the macOS programs or libraries in a folder, for code signing.

    python scripts/list_macho.py {library|program} FOLDER

Prints paths separated by NUL. Looks at the contents, because Python packages
carry libraries under many names. Symbolic links are skipped: the file they point
to is listed itself.
"""

from __future__ import annotations

import os
import struct
import sys
from collections.abc import Iterator
from pathlib import Path

MACHO_64 = 0xFEEDFACF
FAT = 0xCAFEBABE
ARM64 = 0x0100000C
#: Load commands that hold the minimum version.
BUILD_VERSION = 0x32
VERSION_MIN_MACOS = 0x24
#: Values of ``filetype`` in the header. Object files (1) need no signature.
KINDS = {2: "program", 6: "library", 8: "library"}


def kind(path: Path) -> str | None:
    with path.open("rb") as handle:
        header = handle.read(32)
        if len(header) < 32:
            return None
        magic, count = struct.unpack(">II", header[:8])
        if magic == FAT:
            # Java classes start with the same four bytes, followed by a version
            # number that is higher than any realistic number of architectures.
            if not 0 < count < 30:
                return None
            handle.seek(struct.unpack(">I", header[16:20])[0])
            header = handle.read(16)
            if len(header) < 16:
                return None
        magic, _, _, filetype = struct.unpack("<IIII", header[:16])
    return KINDS.get(filetype) if magic == MACHO_64 else None


def minimum_macos(path: Path) -> tuple[int, int] | None:
    """The oldest macOS that an Apple Silicon file says it runs on.

    The names of Python packages say this too, but not always truthfully.
    """
    content = path.read_bytes()
    offset = 0
    if struct.unpack_from(">I", content)[0] == FAT:
        for index in range(struct.unpack_from(">I", content, 4)[0]):
            cpu, _, start = struct.unpack_from(">III", content, 8 + 20 * index)
            if cpu == ARM64:
                offset = start
    if struct.unpack_from("<I", content, offset)[0] != MACHO_64:
        return None

    commands = struct.unpack_from("<I", content, offset + 16)[0]
    position = offset + 32
    for _ in range(commands):
        command, size = struct.unpack_from("<II", content, position)
        if command in (BUILD_VERSION, VERSION_MIN_MACOS):
            # The first has the platform in between.
            start = position + (12 if command == BUILD_VERSION else 8)
            version = struct.unpack_from("<I", content, start)[0]
            return version >> 16, version >> 8 & 0xFF
        position += size
    return None


def find(folder: Path, wanted: str) -> Iterator[Path]:
    for directory, _, names in os.walk(folder):
        for name in sorted(names):
            path = Path(directory, name)
            if path.is_file() and not path.is_symlink() and kind(path) == wanted:
                yield path


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in KINDS.values():
        raise SystemExit(__doc__)
    for path in find(Path(sys.argv[2]), sys.argv[1]):
        sys.stdout.buffer.write(os.fsencode(path) + b"\0")


if __name__ == "__main__":
    main()
