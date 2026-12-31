import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect_licenses
from collect_licenses import Package, is_allowed, npm_packages, render


class IsAllowed(unittest.TestCase):
    def test_allowed(self) -> None:
        for expression in (
            "MIT",
            "MIT/Apache-2.0",
            "GPL-3.0-only OR MIT",
            "Apache-2.0 WITH LLVM-exception",
            "(MIT OR GPL-2.0-only) AND Unicode-3.0",
            "Apache-2.0 AND ISC",
        ):
            self.assertTrue(is_allowed(expression), expression)

    def test_not_allowed(self) -> None:
        for expression in (
            "",
            "GPL-3.0-only",
            "MIT AND GPL-3.0-only",
            "GPL-3.0-only AND MIT",
            "GPL-2.0-only OR LGPL-2.1-only",
            "GPL-2.0-only WITH Classpath-exception-2.0",
            "SEE LICENSE IN LICENSE.txt",
            "MIT OR",
            "(MIT",
            "MIT)",
        ):
            self.assertFalse(is_allowed(expression), expression)


class Folders(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def package(self, name: str, license: str = "MIT") -> Package:
        (self.root / name).mkdir(exist_ok=True)
        return Package(name, "1.0.0", license, f"https://example.com/{name}", self.root / name)


class Render(Folders):
    def test_the_same_text_is_printed_once(self) -> None:
        self.write("one/LICENSE", "Some  text\n")
        self.write("two/license-mit.txt", "Some text")
        self.write("two/vendor/COPYING", "Other text")
        result = render("Title", [self.package("two"), self.package("one")])
        self.assertIn("For: one 1.0.0, two 1.0.0", result)
        self.assertIn("For: two 1.0.0\n", result)
        self.assertEqual(1, len(result.split("Some  text")) - 1)
        self.assertIn("Source: https://example.com/one", result)

    def test_stops_at_a_licence_that_is_not_allowed(self) -> None:
        self.write("one/LICENSE", "text")
        for license in ("AGPL-3.0-only", ""):
            with self.assertRaisesRegex(SystemExit, "one 1.0.0"):
                render("Title", [self.package("one", license)])

    def test_stops_without_a_text(self) -> None:
        self.write("one/LICENSE.spdx", "no real text")
        self.write("one/copying.rs", "code")
        with self.assertRaisesRegex(SystemExit, "no licence text"):
            render("Title", [self.package("one")])


class Npm(Folders):
    def setUp(self) -> None:
        super().setUp()
        tools = {
            f"node_modules/{name}": {"version": "9.0.0", "license": "MIT"}
            for name in collect_licenses.BUILD_TOOLS
        }
        packages = {
            "": {"name": "app"},
            "node_modules/react": {"version": "18.0.0", "license": "MIT"},
            "node_modules/a/node_modules/react": {"version": "17.0.0", "license": "MIT"},
            "node_modules/not-bundled": {"version": "1.0.0", "license": "GPL-3.0-only"},
        }
        self.write("package-lock.json", json.dumps({"packages": packages | tools}))

    def bundle(self, *items: tuple[str, str]) -> None:
        report = [{"name": name, "version": version} for name, version in items]
        self.write("dist/.vite/licenses.json", json.dumps(report))

    def test_only_what_is_in_the_bundle(self) -> None:
        self.bundle(("react", "17.0.0"))
        found = {package.name: package for package in npm_packages(self.root)}
        self.assertEqual({"react", *collect_licenses.BUILD_TOOLS}, found.keys())
        self.assertEqual(self.root / "node_modules/a/node_modules/react", found["react"].folder)

    def test_stops_when_the_lock_file_differs(self) -> None:
        self.bundle(("react", "19.0.0"))
        with self.assertRaisesRegex(SystemExit, "19.0.0"):
            npm_packages(self.root)

    def test_stops_without_a_build(self) -> None:
        with self.assertRaisesRegex(SystemExit, "npm run build"):
            npm_packages(self.root)


class ExtraTexts(unittest.TestCase):
    def test_every_file_exists_and_is_used(self) -> None:
        named = {name for names in collect_licenses.MISSING_TEXTS.values() for name in names}
        present = {path.name for path in collect_licenses.EXTRA_TEXTS.iterdir()}
        self.assertEqual(present, named)


if __name__ == "__main__":
    unittest.main()
