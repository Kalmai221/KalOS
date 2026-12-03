"""The KalOS launcher's helper.

usage: apps.py list          the apps a menu should show, as JSON
       apps.py launch ID     start one of them (ID as printed by list)
"""
import json
import subprocess
import sys
from configparser import ConfigParser
from pathlib import Path

DIRS = (Path.home() / ".local/share/applications", Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        # Flathub apps
        Path.home() / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"))


def entry(path):
    parser = ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding="utf-8")
        return dict(parser["Desktop Entry"])
    except Exception:  # a broken launcher is left out
        return {}


def applications():
    found, seen = {}, set()
    for folder in DIRS:
        for path in sorted(folder.glob("*.desktop")) if folder.is_dir() else []:
            if path.name in seen:
                continue
            seen.add(path.name)  # an earlier folder wins, even if it hides the app
            data = entry(path)
            if (data.get("Type") != "Application" or not data.get("Name")
                    or data.get("NoDisplay") == "true" or data.get("Hidden") == "true"):
                continue
            only = [d for d in data.get("OnlyShowIn", "").split(";") if d]
            if only and "KDE" not in only:
                continue
            found[path.name] = {"id": path.name, "name": data["Name"], "icon": data.get("Icon", "application-x-executable"),
                                "about": data.get("GenericName") or data.get("Comment", ""),
                                "words": " ".join((data.get("Name", ""), data.get("GenericName", ""),
                                                   data.get("Comment", ""), data.get("Keywords", ""))).lower(),
                                "path": str(path)}
    return found


def main():
    if sys.argv[1:2] == ["list"]:
        apps = sorted(applications().values(), key=lambda a: a["name"].lower())
        print(json.dumps([{k: v for k, v in a.items() if k != "path"} for a in apps]))
        return 0
    if sys.argv[1:2] == ["launch"] and len(sys.argv) == 3:
        app = applications().get(sys.argv[2])
        if app:  # only something from the list above
            subprocess.Popen(["kioclient", "exec", app["path"]], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 0
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
