"""An imitation of PyPI with a newer yt-dlp, made from the files that are installed."""

from __future__ import annotations

import base64
import functools
import hashlib
import importlib
import io
import zipfile
from pathlib import Path

import httpx

NEEDED_EXTRACTORS = {
    *("__init__", "common", "extractors", "lazy_extractors"),
    # yt-dlp itself imports these three.
    *("adobepass", "afreecatv", "openload"),
}


@functools.cache
def installed_files(package: str) -> dict[str, bytes]:
    """The real files, so the self-test runs against the real yt-dlp.

    The hundreds of extractors for other sites would only make these tests slow.
    """
    folder = Path(importlib.import_module(package).__file__).parent
    return {
        f"{package}/{path.relative_to(folder).as_posix()}": path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and (path.parent.name != "extractor" or path.stem in NEEDED_EXTRACTORS)
    }


def wheel(name: str, version: str, files: dict[str, bytes], metadata: str = "") -> bytes:
    """Build a wheel. The same one is needed twice, for its hash and its download."""
    info = f"{name}-{version}.dist-info"
    head = f"Metadata-Version: 2.4\nName: {name}\n{metadata}"
    files = files | {f"{info}/METADATA": head.encode()}
    record = "".join(
        f"{path},sha256="
        + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        + f",{len(data)}\n"
        for path, data in files.items()
    )
    record += f"{info}/RECORD,,\n"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, data in (files | {f"{info}/RECORD": record.encode()}).items():
            # The date in ZipInfo is fixed, so building twice gives the same file.
            archive.writestr(zipfile.ZipInfo(path), data)
    return buffer.getvalue()


class FakePyPI:
    def __init__(self) -> None:
        self.latest = "2099.1.1"
        self.reported_version: str | None = None
        #: Changes to the files of yt-dlp: name, old text, new text.
        self.changes: list[tuple[str, str, str]] = []
        self.wrong_hash_for = ""
        self.host = "files.pythonhosted.org"
        self.offline = False
        self.requests: list[str] = []

    def _wheel(self, name: str, version: str) -> bytes:
        files = dict(installed_files(name))
        if name == "yt_dlp_ejs":
            files["yt_dlp_ejs/_version.py"] = f'version = "{version}"\n'.encode()
            return wheel(name, version, files)
        module = f'__version__ = "{self.reported_version or version}"\n'
        extra = (
            'CHANNEL = "stable"\nORIGIN = "x"\nRELEASE_GIT_HEAD = VARIANT = UPDATE_HINT = None\n'
        )
        files["yt_dlp/version.py"] = (module + extra).encode()
        for path, old, new in self.changes:
            assert old.encode() in files[path]
            files[path] = files[path].replace(old.encode(), new.encode())
        needs = "Requires-Dist: requests; extra == 'default'\n"
        needs += "Requires-Dist: yt-dlp-ejs==9.9.9; extra == 'default'\n"
        return wheel(name, version, files, needs)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if self.offline:
            raise httpx.ConnectError("no network")
        if request.url.host == "files.pythonhosted.org":
            name, version, *_ = request.url.path.rsplit("/", 1)[-1].split("-")
            return httpx.Response(200, content=self._wheel(name, version))

        _, _, project, *rest = request.url.path.split("/")
        name = project.replace("-", "_")
        version = rest[0] if rest[0] != "json" else self.latest
        digest = hashlib.sha256(self._wheel(name, version)).hexdigest()
        filename = f"{name}-{version}-py3-none-any.whl"
        source = {"packagetype": "sdist", "filename": "x.tar.gz", "yanked": False}
        built = {
            "packagetype": "bdist_wheel",
            "filename": filename,
            "yanked": False,
            "url": f"https://{self.host}/packages/{filename}",
            "digests": {"sha256": "0" * 64 if project == self.wrong_hash_for else digest},
        }
        return httpx.Response(200, json={"info": {"version": version}, "urls": [source, built]})


def client_for(fake: FakePyPI) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(fake))
