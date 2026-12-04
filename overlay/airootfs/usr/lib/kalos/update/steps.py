"""A release's own scripts:  steps.py before|after OLD_VERSION NEW_VERSION

Runs the scripts from the repository's migrations/ folder that are newer than OLD_VERSION and not
newer than NEW_VERSION, oldest first, as root: <version>.before.sh before the packages are
upgraded, <version>.sh after. apply.py always starts the copy of this file, and of the scripts,
that belongs to the release being installed.
"""
import os
import subprocess
import sys
from pathlib import Path

import core

# beside this copy: the installed system, or the new package unpacked to run its "before" steps
SCRIPTS = Path(__file__).resolve().parents[3] / "share/kalos/migrations"


def pending(when, old, new):
    found = []
    for path in SCRIPTS.glob("*.sh"):
        version = path.name.removesuffix(".sh")
        if version.endswith(".before") != (when == "before"):
            continue
        number = core.numbers(version.removesuffix(".before"))
        if number and core.numbers(old) < number <= core.numbers(new):
            found.append((number, path))
    return [path for _, path in sorted(found)]


def main():
    when, old, new = sys.argv[1:4]
    for script in pending(when, old, new):
        version = script.name.removesuffix(".sh").removesuffix(".before")
        print(f"==> Running the {version} step ({when} the upgrade)", flush=True)
        if subprocess.run(["bash", "-euo", "pipefail", str(script)],
                          env=dict(os.environ, KALOS_FROM=old, KALOS_TO=new)).returncode:
            print(f"error: the {version} step failed", flush=True)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
