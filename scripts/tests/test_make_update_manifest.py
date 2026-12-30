import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_update_manifest


def tauri_file(algorithm: bytes, key_id: bytes, size: int) -> str:
    payload = base64.b64encode(algorithm + key_id + bytes(size)).decode()
    return base64.b64encode(f"untrusted comment: test\n{payload}\n".encode()).decode()


KEY = b"\x01" * 8
PUBKEY = tauri_file(b"Ed", KEY, 32)


class ManifestTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.names = [
            template.format(version="1.2.0") for template in make_update_manifest.PLATFORMS.values()
        ]
        for name in self.names:
            (self.folder / name).write_bytes(b"update")
            self.sign(name, KEY)

    def sign(self, name, key_id):
        (self.folder / f"{name}.sig").write_text(tauri_file(b"ED", key_id, 64))

    def run_main(self, *extra, base_url="https://example.org/v1.2.0/"):
        output = self.folder / "latest.json"
        make_update_manifest.main(
            ["--artifacts", str(self.folder), "--version", "1.2.0"]
            + ["--base-url", base_url, "--output", str(output), *extra]
        )
        return json.loads(output.read_text(encoding="utf-8"))

    def test_contents(self):
        notes = self.folder / "notes.md"
        notes.write_text("Sneller én beter\n", encoding="utf-8")
        manifest = self.run_main("--notes-file", str(notes), "--pubkey", PUBKEY)
        self.assertEqual(manifest["version"], "1.2.0")
        self.assertEqual(manifest["notes"], "Sneller én beter")
        self.assertRegex(manifest["pub_date"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(set(manifest["platforms"]), {"darwin-aarch64", "windows-x86_64"})
        windows = manifest["platforms"]["windows-x86_64"]
        self.assertEqual(windows["url"], "https://example.org/v1.2.0/TrendKnip_1.2.0_x64-setup.exe")
        self.assertEqual(windows["signature"], (self.folder / f"{self.names[1]}.sig").read_text())

    def test_missing_files(self):
        (self.folder / f"{self.names[0]}.sig").unlink()
        with self.assertRaisesRegex(SystemExit, "Missing signature"):
            self.run_main()
        (self.folder / self.names[0]).unlink()
        with self.assertRaisesRegex(SystemExit, "Missing update file"):
            self.run_main()

    def test_wrong_key(self):
        self.sign(self.names[1], b"\x02" * 8)
        with self.assertRaisesRegex(SystemExit, "different key"):
            self.run_main("--pubkey", PUBKEY)

    def test_damaged_signature(self):
        (self.folder / f"{self.names[0]}.sig").write_text("not a signature")
        with self.assertRaisesRegex(SystemExit, "not a valid"):
            self.run_main()

    def test_insecure_address(self):
        with self.assertRaisesRegex(SystemExit, "https"):
            self.run_main(base_url="http://example.org")


if __name__ == "__main__":
    unittest.main()
