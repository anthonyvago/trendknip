import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import list_macho


def thin(filetype: int) -> bytes:
    return struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, filetype, 0, 0, 0, 0)


class ListMachoTest(unittest.TestCase):
    def test_recognises_files_by_contents(self):
        universal = struct.pack(">7I", 0xCAFEBABE, 1, 0x0100000C, 0, 64, 32, 0)
        samples = {
            "bin/python3.12": thin(2),
            "bin/tool": universal.ljust(64, b"\0") + thin(2),
            "lib/libpython.dylib": thin(6),
            "lib/module.so": thin(8),
            "object.o": thin(1),
            "Main.class": struct.pack(">II", 0xCAFEBABE, 52).ljust(64, b"\0"),
            "script.sh": b"#!/bin/sh\n" * 10,
            "empty": b"",
            "cut-off": universal,
        }
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for relative, content in samples.items():
                (folder / relative).parent.mkdir(exist_ok=True)
                (folder / relative).write_bytes(content)
            (folder / "bin/python3").symlink_to("python3.12")

            def found(kind):
                return sorted(
                    p.relative_to(folder).as_posix() for p in list_macho.find(folder, kind)
                )

            self.assertEqual(found("program"), ["bin/python3.12", "bin/tool"])
            self.assertEqual(found("library"), ["lib/libpython.dylib", "lib/module.so"])

    def test_reads_the_minimum_version(self):
        def program(command):
            header = struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 2, 2, 0, 0, 0)
            return header + struct.pack("<4I", 0x19, 16, 0, 0) + command

        new = program(struct.pack("<6I", 0x32, 24, 1, 14 << 16 | 2 << 8, 0, 0))
        old = program(struct.pack("<4I", 0x24, 16, 11 << 16, 0))
        universal = struct.pack(">12I", 0xCAFEBABE, 2, 7, 3, 48, 0, 0, 0x0100000C, 0, 64, 0, 0)
        samples = {
            new: (14, 2),
            old: (11, 0),
            program(struct.pack("<2I", 0x1B, 8)): None,
            universal.ljust(64, b"\0") + new: (14, 2),
        }
        with tempfile.TemporaryDirectory() as name:
            for content, expected in samples.items():
                path = Path(name, "file")
                path.write_bytes(content)
                self.assertEqual(list_macho.minimum_macos(path), expected)


if __name__ == "__main__":
    unittest.main()
