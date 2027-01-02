"""Print the name, version, licence, and licence text of every installed package.

Runs inside the bundled Python, so the list matches what is shipped.
"""

from __future__ import annotations

import sys
from importlib.metadata import distributions
from pathlib import Path

RULE = "=" * 78

#: Texts from the source of packages that leave them out of their wheels.
TEXTS = Path(__file__).parent / "license_texts_python"

missing = []

for dist in sorted(distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
    meta = dist.metadata
    classifiers = [c for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    declared = meta.get("License-Expression") or (meta.get("License") or "").split("\n")[0]
    print(RULE)
    print(meta["Name"], dist.version)
    print("License:", declared or "; ".join(classifiers) or "see the project page")
    print("Project:", meta.get("Home-page") or "; ".join(meta.get_all("Project-URL") or [])[:300])
    found = False
    for file in dist.files or []:
        name = file.name.upper()
        if name.startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE")) and ".PY" not in name:
            try:
                print("\n" + file.read_text(encoding="utf-8"))
                found = True
            except (OSError, UnicodeDecodeError):
                continue
    own = TEXTS / f"{(meta['Name'] or '').lower()}.txt"
    if own.is_file():
        # Also next to a text of its own, for the parts of others in a wheel.
        print("\n" + own.read_text(encoding="utf-8"))
    elif not found:
        missing.append(meta["Name"])

if missing:
    sys.exit(f"No licence text for {', '.join(missing)}. Add it to {TEXTS}.")
