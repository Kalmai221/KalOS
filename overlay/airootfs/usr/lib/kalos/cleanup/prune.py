"""Forgets removed apps: taskbar pins, launcher pins and "used often", default apps, start-up entries.

Runs as the signed-in user whenever the installed launchers change (kalos-prune.path), so it does
not matter whether an app was removed in KalOS Packages, with pacman or yay, or from Flathub.

Only things pointing at an app that is no longer installed are touched.
"""
import json
import os
import shutil
import subprocess
import sys
from configparser import ConfigParser
from pathlib import Path

HOME = Path.home()
APP_DIRS = (HOME / ".local/share/applications", Path("/usr/local/share/applications"), Path("/usr/share/applications"),
            HOME / ".local/share/flatpak/exports/share/applications", Path("/var/lib/flatpak/exports/share/applications"))
MIMEAPPS = HOME / ".config/mimeapps.list"
AUTOSTART = HOME / ".config/autostart"


def installed():
    """Ids of every launcher there is, in any form: "kate.desktop", also "folder-name.desktop"."""
    found = set()
    for folder in APP_DIRS:
        if folder.is_dir():
            for path in folder.rglob("*.desktop"):
                if path.exists():  # a link left behind by a removed Flathub app does not count
                    found.add(str(path.relative_to(folder)).replace("/", "-"))
    return found


def missing(entry, present):
    """Is this "applications:x.desktop" or "x.desktop" an app that is gone? Anything else is kept."""
    name = entry.removeprefix("applications:")
    return name.endswith(".desktop") and "/" not in name and ":" not in name and name not in present


def plasma(script):
    done = subprocess.run(["busctl", "--user", "--json=short", "call", "org.kde.plasmashell", "/PlasmaShell",
                           "org.kde.PlasmaShell", "evaluateScript", "s", script], capture_output=True, text=True, timeout=30)
    try:
        return json.loads(done.stdout)["data"][0]
    except (ValueError, KeyError, IndexError):
        return ""


PINS = """
var out = [];
panels().forEach(function (p) {
    p.widgets().forEach(function (w) {
        var key = w.type == "org.kde.plasma.icontasks" || w.type == "org.kde.plasma.taskmanager" ? "launchers"
                : w.type == "org.kalos.launcher" ? "pinned" : "";
        if (!key) return;
        w.currentConfigGroup = ["General"];
        out.push({id: w.id, key: key, value: String(w.readConfig(key, "")),
                  used: key == "pinned" ? String(w.readConfig("used", "{}")) : ""});
    });
});
print(JSON.stringify(out));
"""


def write_widget(widget, key, value):
    plasma(f'panels().forEach(function (p) {{ p.widgets().forEach(function (w) {{ if (w.id == {int(widget)}) {{'
           f'w.currentConfigGroup = ["General"]; w.writeConfig({json.dumps(key)}, {json.dumps(value)}); w.reloadConfig(); }} }}); }});')


def prune_panels(present):
    try:
        widgets = json.loads(plasma(PINS))
    except ValueError:
        return []
    gone = []
    for widget in widgets:
        entries = [e for e in widget["value"].split(",") if e]
        kept = [e for e in entries if not missing(e, present)]
        if len(kept) != len(entries):
            gone += [e for e in entries if e not in kept]
            write_widget(widget["id"], widget["key"], kept)
        try:
            used = json.loads(widget["used"] or "{}")
        except ValueError:
            used = {}
        still = {name: count for name, count in used.items() if not missing(name, present)}
        if len(still) != len(used):
            write_widget(widget["id"], "used", json.dumps(still))
    return gone


def prune_defaults(present):
    """Take removed apps out of "open with", so another installed app is used."""
    if not MIMEAPPS.is_file():
        return
    parser = ConfigParser(interpolation=None, strict=False, delimiters=("=",))
    parser.optionxform = str
    try:
        parser.read(MIMEAPPS, encoding="utf-8")
    except Exception:
        return  # not ours to repair
    changed = False
    for section in parser.sections():
        for mime, value in list(parser[section].items()):
            apps = [a for a in value.split(";") if a]
            kept = [a for a in apps if not missing(a, present)]
            if len(kept) != len(apps):
                changed = True
                if kept:
                    parser[section][mime] = ";".join(kept) + (";" if value.endswith(";") else "")
                else:
                    del parser[section][mime]
    if changed:
        with MIMEAPPS.open("w", encoding="utf-8") as handle:
            parser.write(handle, space_around_delimiters=False)


def prune_autostart():
    """A start-up entry whose program no longer exists would only fail."""
    for path in AUTOSTART.glob("*.desktop") if AUTOSTART.is_dir() else []:
        parser = ConfigParser(interpolation=None, strict=False, delimiters=("=",))
        parser.optionxform = str
        try:
            parser.read(path, encoding="utf-8")
            words = parser["Desktop Entry"]["Exec"].split()
        except Exception:
            continue
        program = words[0].strip('"') if words else ""
        if program and "=" not in program and not shutil.which(program):
            path.unlink(missing_ok=True)


def main():
    present = installed()
    # if hardly anything is found, something is wrong with the folders: change nothing
    if len(present) < 5:
        return 0
    gone = prune_panels(present)
    prune_defaults(present)
    prune_autostart()
    subprocess.run(["kbuildsycoca6"], capture_output=True, timeout=60)
    if gone:
        print("forgot:", " ".join(sorted(set(gone))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
