import base64
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_update_key
import publish_update
import update_test
from make_update_manifest import PLATFORMS


def tauri_file(key: bytes, size: int, comment: str = "test") -> str:
    payload = base64.b64encode(b"ED" + key + bytes(size)).decode()
    return base64.b64encode(f"untrusted comment: {comment}\n{payload}\n".encode()).decode()


KEY, OTHER_KEY = b"\x01" * 8, b"\x02" * 8
PUBKEY = tauri_file(KEY, 32)


class CheckKeys(unittest.TestCase):
    complete = {"TAURI_SIGNING_PRIVATE_KEY": "secret", "TRENDKNIP_UPDATE_PUBKEY": PUBKEY}

    def check(self, environment, key=KEY):
        def sign(file):
            if key is None:
                raise subprocess.CalledProcessError(1, "signer")
            file.with_name(file.name + ".sig").write_text(tauri_file(key, 64))

        with contextlib.redirect_stdout(io.StringIO()) as output:
            check_update_key.check_keys(environment, sign)
        return output.getvalue()

    def test_a_working_pair(self):
        self.assertIn("work", self.check(self.complete))

    def test_says_what_is_wrong(self):
        private = tauri_file(KEY, 100, "rsign encrypted secret key")
        for change, key, message in (
            ({"TAURI_SIGNING_PRIVATE_KEY": ""}, KEY, "TAURI_SIGNING_PRIVATE_KEY is missing"),
            ({"TRENDKNIP_UPDATE_PUBKEY": " "}, KEY, "TRENDKNIP_UPDATE_PUBKEY is missing"),
            ({"TRENDKNIP_UPDATE_PUBKEY": private}, KEY, "holds the private key"),
            ({"TRENDKNIP_UPDATE_PUBKEY": "no key"}, KEY, "do not belong together"),
            ({}, OTHER_KEY, "do not belong together"),
            ({}, None, "Signing failed"),
        ):
            with self.subTest(message), self.assertRaisesRegex(SystemExit, message):
                self.check(self.complete | change, key)


class Publish(unittest.TestCase):
    """Uses an imitation of GitHub: a dictionary of tag -> files."""

    base = "https://github.com/owner/name/releases/download"

    def setUp(self):
        self.releases = {}
        self.add_version("1.2.0")
        for name, replacement in (("gh", self.gh), ("fetch", self.fetch)):
            patch = mock.patch.object(publish_update, name, replacement)
            patch.start()
            self.addCleanup(patch.stop)
        environment = {"GH_REPO": "owner/name", "TRENDKNIP_UPDATE_PUBKEY": PUBKEY}
        patch = mock.patch.dict("os.environ", environment)
        patch.start()
        self.addCleanup(patch.stop)

    def add_version(self, version, key=KEY):
        names = {name: file.format(version=version) for name, file in PLATFORMS.items()}
        platforms = {
            name: {"signature": tauri_file(key, 64), "url": f"{self.base}/v{version}/{file}"}
            for name, file in names.items()
        }
        manifest = json.dumps({"version": version, "platforms": platforms}).encode()
        files = dict.fromkeys(names.values(), b"update")
        self.releases[f"v{version}"] = files | {"latest.json": manifest}

    def gh(self, _release, action, *arguments):
        if action == "list":
            return json.dumps([{"tagName": tag} for tag in self.releases])
        tag = arguments[0]
        if action == "create":
            self.assertIn("--latest=false", arguments)
            self.releases[tag] = {}
        elif action == "upload":
            self.releases[tag]["latest.json"] = Path(arguments[1]).read_bytes()
        elif action == "download":
            folder = Path(arguments[arguments.index("--dir") + 1])
            (folder / "latest.json").write_bytes(self.releases[tag]["latest.json"])
        return ""

    def fetch(self, url):
        tag, name = url.removeprefix(self.base + "/").split("/")
        return self.releases.get(tag, {}).get(name)

    def publish(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()):
            publish_update.main(list(arguments))
        return {
            channel: json.loads(self.releases[channel]["latest.json"])["version"]
            for channel in ("stable", "beta")
            if channel in self.releases
        }

    def test_a_normal_release_goes_to_both_channels(self):
        self.assertEqual(self.publish("v1.2.0"), {"stable": "1.2.0", "beta": "1.2.0"})

    def test_a_pre_release_only_goes_to_beta(self):
        self.assertEqual(self.publish("v1.2.0", "--prerelease"), {"beta": "1.2.0"})
        self.assertEqual(self.publish("v1.2.0"), {"stable": "1.2.0", "beta": "1.2.0"})

    def test_a_channel_never_goes_back(self):
        self.add_version("1.10.0")
        self.publish("v1.10.0", "--prerelease")
        self.assertEqual(self.publish("v1.2.0"), {"stable": "1.2.0", "beta": "1.10.0"})

    def test_offers_nothing_that_would_not_install(self):
        del self.releases["v1.2.0"]["TrendKnip_1.2.0_x64-setup.exe"]
        self.add_version("1.3.0", OTHER_KEY)
        self.releases["v1.4.0"] = self.releases["v1.2.0"]
        for tag, message in (
            ("v1.2.0", "does not exist"),
            ("v1.3.0", "another key"),
            ("v1.4.0", "not for 1.4.0"),
        ):
            with self.subTest(tag), self.assertRaisesRegex(SystemExit, message):
                self.publish(tag)
        self.assertNotIn("stable", self.releases)
        self.assertNotIn("beta", self.releases)


class UpdateTest(unittest.TestCase):
    def test_looks_for_texts_that_are_in_the_interface(self):
        folder = ROOT / "frontend" / "src" / "i18n" / "en"
        texts = "\n".join(path.read_text(encoding="utf-8") for path in folder.glob("*.ts"))
        for name in "INSTALLED CHECK CURRENT AVAILABLE DOWNLOAD BAD_SIGNATURE CLOSE READY INSTALL UPDATED CONTINUE".split():
            self.assertRegex(texts, f"'{re.escape(getattr(update_test, name))}")

    def test_the_server_is_the_one_in_the_test_build(self):
        script = (ROOT / "scripts" / "lib" / "build_common.sh").read_text(encoding="utf-8")
        self.assertIn(f'UPDATE_TEST_SERVER="http://127.0.0.1:{update_test.SERVER_PORT}"', script)

    def test_the_app_looks_in_the_same_folder(self):
        source = (ROOT / "src-tauri" / "src" / "update_test.rs").read_text(encoding="utf-8")
        self.assertIn(f'FOLDER: &str = "{update_test.CONTROL.name}"', source)

    def test_the_build_looks_for_the_text_in_the_remote_control(self):
        script = (ROOT / "scripts" / "lib" / "build_common.sh").read_text(encoding="utf-8")
        (notice,) = re.findall(r'UPDATE_TEST_NOTICE="(.*?)"', script)
        source = (ROOT / "src-tauri" / "src" / "update_test.rs").read_text(encoding="utf-8")
        self.assertIn(notice, source)


@unittest.skipIf(sys.platform == "win32", "runs in Git Bash there, which may not be on the path")
class CheckProgram(unittest.TestCase):
    """check_program in build_common.sh, with a small file as the program."""

    url = "https://github.com/owner/name/releases/download/{channel}/latest.json"

    def result(self, contents, **environment):
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder, "program")
            program.write_bytes(b"\x00\xff" + "\x00".join(contents).encode() + b"\x00")
            command = f'source scripts/lib/build_common.sh; check_program "{program}"'
            return subprocess.run(
                ["bash", "-euc", command],
                cwd=ROOT,
                env={"PATH": "/usr/bin:/bin", **environment},
                capture_output=True,
                text=True,
            )

    def test_a_normal_build(self):
        settings = {"TRENDKNIP_UPDATE_URL": self.url, "TRENDKNIP_UPDATE_PUBKEY": PUBKEY + "\n"}
        notice = "built for scripts/test_update.sh and may not be released"
        address = f"http://127.0.0.1:{update_test.SERVER_PORT}/beta/latest.json"
        good = [self.url, PUBKEY]
        self.assertEqual(self.result(good, **settings).returncode, 0)
        self.assertEqual(self.result([]).returncode, 0)
        for contents, message in (
            ([*good, notice], "remote control"),
            ([*good, address], "address of the update test"),
            ([self.url], "public key"),
            ([PUBKEY], "does not contain https"),
        ):
            with self.subTest(message):
                result = self.result(contents, **settings)
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
