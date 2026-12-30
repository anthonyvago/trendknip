"""Publishes in a process of its own, so a test can kill it halfway."""

from __future__ import annotations

import sys

from publish_fixtures import stand_ins

from trendknip.publish import service
from trendknip.publish.sender import sender
from trendknip.publish.validation import PublishRequest


def main() -> None:
    # The test needs a moment to register this process before it can kill it.
    sys.stdin.read(2)
    stand_ins(setattr)
    service.publish(PublishRequest.model_validate_json(sys.argv[1]))
    sender.wait()


if __name__ == "__main__":
    main()
