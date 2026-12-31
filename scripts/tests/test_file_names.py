"""File names that macOS and Windows cannot tell apart."""

from __future__ import annotations

import subprocess
import unittest
from collections import defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]


class FileNames(unittest.TestCase):
    def test_no_modules_that_differ_only_in_capitals(self) -> None:
        """Without the extension: that is how TypeScript imports them."""
        listing = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout
        names: defaultdict[str, set[str]] = defaultdict(set)
        for line in listing.splitlines():
            path = PurePosixPath(line)
            stem = str(path.with_name(path.name.split(".")[0] or path.name))
            names[stem.lower()].add(stem)
        self.assertEqual([same for same in names.values() if len(same) > 1], [])


if __name__ == "__main__":
    unittest.main()
