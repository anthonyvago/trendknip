import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import find_telemetry


class FindTelemetryTest(unittest.TestCase):
    def test_finds_addresses_in_libraries_only(self):
        address = b"\0https://mobile.events.data.microsoft.com/x\0"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("tool/lib.so.1.2", "tool/notes.txt", "onnxruntime/capi/core.dll"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b"\x7fELF" + address)
            (root / "onnxruntime" / "other.dylib").write_bytes(b"play.googleapis.com")

            found = [(p.relative_to(root).as_posix(), a) for p, a in find_telemetry.find(root)]

        self.assertEqual(
            found,
            [("onnxruntime/other.dylib", "play.goo"), ("tool/lib.so.1.2", "events.data.microsoft.com")],
        )


if __name__ == "__main__":
    unittest.main()
