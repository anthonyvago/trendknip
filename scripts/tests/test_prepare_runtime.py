import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_runtime

VERSION = ".".join(map(str, sys.version_info[:3]))
TAG = sys.implementation.cache_tag


class Bytecode(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patch = mock.patch.object(prepare_runtime, "RESOURCES", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, name, text="x = 1\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path.parent / "__pycache__" / f"{path.stem}.{TAG}.pyc"

    def compile(self):
        with contextlib.redirect_stdout(io.StringIO()):
            prepare_runtime.compile_python(Path(sys.executable), VERSION)

    def test_bytecode_does_not_depend_on_the_date_of_the_source(self):
        compiled = self.write("backend/app.py")
        self.compile()
        # PEP 552: 0b01 means a hash instead of a date, and 0b10 that it is checked.
        self.assertEqual(1, int.from_bytes(compiled.read_bytes()[4:8], "little"))

    def test_skips_what_would_get_too_long(self):
        name = "python/" + "a" * 160
        compiled = self.write(f"{name}.py")
        self.compile()
        self.assertFalse(compiled.exists())
        prepare_runtime.check_path_lengths()

    def test_a_broken_file_of_a_package_is_no_problem_but_ours_is(self):
        self.write("python/broken.py", "no python")
        self.compile()
        self.write("backend/broken.py", "no python")
        with self.assertRaises(SystemExit):
            self.compile()

    def test_stops_at_a_path_that_is_too_long(self):
        self.write("python/" + "a" * 100 + "/" + "b" * 100 + ".py")
        with self.assertRaisesRegex(SystemExit, "bbb"):
            prepare_runtime.check_path_lengths()


if __name__ == "__main__":
    unittest.main()
