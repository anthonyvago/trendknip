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


if __name__ == "__main__":
    unittest.main()
