"""Print the name, version, licence, and licence text of every installed package.

Runs inside the bundled Python, so the list matches what is shipped.
"""

from __future__ import annotations

from importlib.metadata import distributions

RULE = "=" * 78

for dist in sorted(distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
    meta = dist.metadata
    classifiers = [c for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    declared = meta.get("License-Expression") or (meta.get("License") or "").split("\n")[0]
    print(RULE)
    print(meta["Name"], dist.version)
    print("License:", declared or "; ".join(classifiers) or "see the project page")
    print("Project:", meta.get("Home-page") or "; ".join(meta.get_all("Project-URL") or [])[:300])
    for file in dist.files or []:
        name = file.name.upper()
        if name.startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE")) and ".PY" not in name:
            try:
                print("\n" + file.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                continue
