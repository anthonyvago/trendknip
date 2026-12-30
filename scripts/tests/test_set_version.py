import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import set_version


class SetVersionTest(unittest.TestCase):
    """Runs on copies of the real files, so a changed layout is noticed here."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in set_version.PLACES:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(set_version.ROOT / name, self.root / name)

    def run_main(self, *argv):
        set_version.main(list(argv), root=self.root)

    def test_changes_only_the_version(self):
        old = set_version.current_version(self.root)
        self.run_main("12.34.56")
        self.assertEqual(set_version.current_version(self.root), "12.34.56")
        for name, patterns in set_version.PLACES.items():
            before = (set_version.ROOT / name).read_text(encoding="utf-8").splitlines()
            after = (self.root / name).read_text(encoding="utf-8").splitlines()
            changed = [(a, b) for a, b in zip(before, after, strict=True) if a != b]
            self.assertEqual(len(changed), len(patterns), name)
            for a, b in changed:
                self.assertEqual(a.replace(old, "12.34.56"), b)

    def test_check_finds_a_difference(self):
        path = self.root / "backend/trendknip/__init__.py"
        path.write_text(path.read_text().replace('__version__ = "', '__version__ = "9'))
        with self.assertRaisesRegex(SystemExit, "differs"):
            self.run_main("--check")

    def test_check_compares_with_a_tag(self):
        self.run_main("1.2.3")
        self.run_main("--check", "v1.2.3")
        with self.assertRaisesRegex(SystemExit, "was expected"):
            self.run_main("--check", "v1.2.4")

    def test_refuses_other_forms(self):
        for value in ("1.2", "1.2.3-beta.1", "latest", '1.2.3"'):
            with self.subTest(value), self.assertRaisesRegex(SystemExit, "Not a version"):
                self.run_main(value)

    def test_a_missing_field_changes_nothing(self):
        (self.root / "frontend/package-lock.json").write_text("{}")
        with self.assertRaisesRegex(SystemExit, "package-lock"):
            self.run_main("9.9.9")
        self.assertNotIn("9.9.9", (self.root / "src-tauri/Cargo.toml").read_text())


if __name__ == "__main__":
    unittest.main()
