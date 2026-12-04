"""Says once, as a notification, that a KalOS update is out. Run by kalos-update-check.timer."""
import subprocess
import sys
from pathlib import Path

import core

SEEN = Path.home() / ".cache/kalos/update-notified"


def main():
    if core.live():
        return 0
    release = core.check()["update"]
    if not release or (SEEN.is_file() and SEEN.read_text() == release["version"]):
        return 0
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text(release["version"])
    answer = subprocess.run(
        ["notify-send", "--app-name=KalOS Update", "--icon=system-software-update", "--action=open=Show update",
         f"KalOS {release['version']} is ready", "See what is new in Settings, under Software Update."],
        capture_output=True, text=True)
    if answer.stdout.strip() == "open":
        subprocess.Popen(["python", "/usr/lib/kalos/settings/main.py", "updates"], start_new_session=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
