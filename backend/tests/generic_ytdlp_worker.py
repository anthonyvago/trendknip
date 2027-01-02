"""The real worker with the real yt-dlp, but pointed at a server of the test."""

import importlib.util
import os
import shutil
import sys

spec = importlib.util.spec_from_file_location("ytdlp_worker", sys.argv[1])
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
# Only this address stands for the internet. Every other local one stays private.
worker.is_public = lambda address: address == "127.0.0.1"
if free := os.environ.get("TEST_FREE_BYTES"):
    worker.shutil.disk_usage = lambda _: shutil._ntuple_diskusage(int(free), 0, int(free))
# The test server has no certificate.
worker.PREVIEW_SCHEMES = {"http"}
worker.main()
