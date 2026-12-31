"""Behaves like yt-dlp as far as the worker uses it, without any network.

The video id decides what happens, see ``REFUSALS`` and ``_info``. Every call is
added to the file in ``FAKE_YTDLP_CALLS``, so tests can count attempts.

The interface tests use videos of a made-up feed. ``FAKE_YTDLP_AS`` (JSON) says which
of the ids here such a video behaves like, and ``FAKE_YTDLP_VIDEO`` is the file that
every other video turns out to be.
"""

import http.cookiejar
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import version
from .networking.exceptions import TransportError

__all__ = ["YoutubeDL", "version"]

#: Texts of yt-dlp and YouTube, as they appear in the source of yt-dlp.
REFUSALS = {
    "bot-check-1": "Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser",
    "forbidden-1": "unable to download video data: HTTP Error 403: Forbidden",
    "ratelimit-1": "Video unavailable. This content isn't available, try again later. "
    "The current session has been rate-limited by YouTube for up to an hour",
    "private-001": "Private video. Sign in if you've been granted access to this video",
    "members-001": "Join this channel to get access to members-only content like this video",
    "removed-001": "Video unavailable. This video has been removed by the uploader",
    "country-001": "The uploader has not made this video available in your country",
    "drm-video-1": "This video is DRM protected",
    "age-video-1": "Sign in to confirm your age. This video may be inappropriate for some users",
    "upcoming-01": "This live event will begin in 3 hours",
    "no-format-1": "Requested format is not available. Use --list-formats for a list",
    "offline-001": "Unable to download webpage: <urlopen error timed out>",
}


#: Which id decides what happens to a video.
ALIASES = json.loads(os.environ.get("FAKE_YTDLP_AS", "{}"))

#: Pretend this much disk space is free, whatever the computer that runs the tests has.
if free := os.environ.get("FAKE_FREE_BYTES"):
    shutil.disk_usage = lambda _path: shutil._ntuple_diskusage(int(free), 0, int(free))


WEBSITE_REFUSALS = {
    "refused": "This video is only available for registered users. Use --username",
    "unsupported": "Unsupported URL: https://videos.example.com",
    "gone": "Unable to download webpage: HTTP Error 404: Not Found",
}

#: Details of other pages below /watch/, on top of those in ``_website``.
WEBSITE_PAGES = {
    "free": {"license": "CC-BY-SA 4.0"},
    "share-alike": {"license": "CC-BY-SA 4.0"},
    "public-domain": {"license": "https://creativecommons.org/publicdomain/zero/1.0/"},
    "unknown-size": {"duration": None, "requested_formats": [{"protocol": "https"}]},
    "silent": {"requested_formats": [{"protocol": "https", "acodec": "none"}]},
    "sound-only": {"requested_formats": [{"protocol": "https", "filesize": 60_000_000}]},
    "license-changed": {"license": "by"},
    "long-title": {"title": "Interview" + "x" * 291, "license": "CC-BY 4.0"},
}
SLOW_S = 20


class DownloadError(Exception):
    def __init__(self, message, cause=None):
        super().__init__(message)
        self.exc_info = (type(cause), cause, None)


def _record(call):
    if path := os.environ.get("FAKE_YTDLP_CALLS"):
        with open(path, "a") as file:
            file.write(call + "\n")


class YoutubeDL:
    def __init__(self, params):
        self.params = params
        self.cookiejar = http.cookiejar.CookieJar()
        self.urlopen = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def add_info_extractor(self, extractor):
        pass

    @staticmethod
    def sanitize_info(info, remove_private_keys=False):
        return info

    def extract_info(self, url, download=True):
        _record("extract")
        assert download is False, "The details have to be checked before the download."
        if "youtube.com/" not in url:
            return self._website(url)
        video_id = url.rsplit("=", 1)[-1]
        role = ALIASES.get(video_id, video_id)
        if role in REFUSALS:
            raise DownloadError(f"ERROR: [youtube] {video_id}: {REFUSALS[role]}")
        if video_id == "crash-video":
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            _record(str(child.pid))
            os._exit(139)
        info = {
            "id": video_id,
            "title": "A talk",
            "channel": "Maker",
            "webpage_url": url,
            "duration": 2,
            "live_status": "not_live",
            "requested_formats": [{"filesize": 60_000}, {"tbr": 160}],
        }
        return info | {
            "live-now-01": {"live_status": "is_live"},
            "long-video1": {"duration": 4 * 3600},
            "large-video": {"requested_formats": [{"filesize": 6_000_000_000}]},
            "huge-video1": {"requested_formats": [{"filesize": 10**18}]},
            "other-video": {"id": "something-else"},
        }.get(role, {})

    def _website(self, url):
        """A website that yt-dlp knows. The end of the address decides what happens."""
        page = url.rsplit("/", 1)[-1]
        if "/list/" in url:
            return self.process_ie_result({"_type": "playlist", "entries": [{}, {}]})
        if page == "slow":
            time.sleep(SLOW_S)
        if page == "unreachable":
            error = TransportError("Failed to resolve 'videos.example.com'")
            raise DownloadError(f"ERROR: [example] {page}: {error}", error)
        if page in WEBSITE_REFUSALS:
            raise DownloadError(f"ERROR: [example] {page}: {WEBSITE_REFUSALS[page]}")
        return {
            "id": page,
            "title": "Interview about old clocks",
            "uploader": "Example Studio",
            "webpage_url": url,
            "duration": 3600,
            "license": "All rights reserved",
            "extractor_key": "Example",
            "requested_formats": [
                {"filesize": 300_000_000, "protocol": "https"},
                {"filesize": 30_000_000, "protocol": "m3u8_native"},
            ],
        } | self._page(page)

    def _page(self, page):
        details = WEBSITE_PAGES.get(page, {})
        # Only a lookup has no number for what is large.
        downloading = self.params["progress_hooks"][0].__class__.__name__ == "Progress"
        if page == "license-changed" and downloading:
            return details | {"license": "All rights reserved"}
        return details

    def process_ie_result(self, info, download=True):
        _record("download")
        if info["id"] == "late-refusal":
            raise DownloadError("ERROR: unable to download video data: HTTP Error 403: Forbidden")
        folder = Path(self.params["paths"]["home"])
        (folder / "source.f137.mp4.part").write_bytes(b"0" * 1000)
        if info["id"] == "bad-file-01":
            (folder / "source.mp4").write_bytes(b"not a video")
            return
        for hook in self.params["progress_hooks"]:
            hook({"status": "downloading", "downloaded_bytes": 30_000})
            if info["id"] == "unknown-size":
                hook(
                    {"status": "downloading", "downloaded_bytes": 40_000, "total_bytes": 6 * 10**9}
                )
        if info["id"] == "sound-only":
            subprocess.run(
                [str(Path(self.params["ffmpeg_location"], "ffmpeg")), "-v", "error"]
                + ["-f", "lavfi", "-i", "sine=d=60", str(folder / "source.m4a")],
                check=True,
            )
            return
        if ALIASES.get(info["id"], info["id"]) == "slow-video1":
            subprocess.run(["/bin/sleep", "60"], check=True)
            time.sleep(60)
        if video := os.environ.get("FAKE_YTDLP_VIDEO"):
            for done in range(40_000, 60_000, 5_000):
                time.sleep(0.3)
                for hook in self.params["progress_hooks"]:
                    hook({"status": "downloading", "downloaded_bytes": done})
            shutil.copy(video, folder / "source.mp4")
            return
        subprocess.run(
            [str(Path(self.params["ffmpeg_location"], "ffmpeg")), "-v", "error"]
            + ["-f", "lavfi", "-i", "testsrc2=s=320x180:d=2", "-f", "lavfi", "-i", "sine=d=2"]
            + ["-c:v", "libx264", "-preset", "ultrafast", str(folder / "source.mp4")],
            check=True,
        )
        for hook in self.params["progress_hooks"]:
            hook({"status": "finished", "downloaded_bytes": 60_000})
            hook({"status": "finished", "downloaded_bytes": 40_000})
