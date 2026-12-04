"""Writes release.json (version, snapshot, notes, packages) and packages.list into a folder.

usage: release-info.py REPOSITORY_ROOT FOLDER
"""
import json
import re
import sys
from pathlib import Path

root, folder = Path(sys.argv[1]), Path(sys.argv[2])


def entries(path):
    lines = (re.sub(r"#.*", "", line).strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line.split()[0] for line in lines if line]


version = re.search(r'^VERSION="([^"]+)"', (root / "config.env").read_text(encoding="utf-8"), re.M).group(1)
notes = root / "RELEASE_NOTES.md"
packages = entries(root / "packages/base.txt")
release = {
    "version": version,
    "snapshot": (root / "snapshot.date").read_text(encoding="utf-8").strip(),
    "notes": notes.read_text(encoding="utf-8").strip() if notes.is_file() else "",
    "packages": packages,
}
folder.mkdir(parents=True, exist_ok=True)
(folder / "release.json").write_text(json.dumps(release, indent=1) + "\n", encoding="utf-8")
(folder / "packages.list").write_text("".join(f"{name}\n" for name in packages), encoding="utf-8")
