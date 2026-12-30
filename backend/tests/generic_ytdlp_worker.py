"""The real worker with the real yt-dlp, but pointed at a server of the test."""

import importlib.util
import sys

spec = importlib.util.spec_from_file_location("ytdlp_worker", sys.argv[1])
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
worker.EXTRACTORS = ["generic"]
worker.main()
