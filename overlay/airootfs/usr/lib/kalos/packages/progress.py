"""How far an install or removal has got, what went wrong, and whether it will fit.

pacman, yay and flatpak print no single percentage, so Tracker reads their messages line by line
and places them on one scale that only moves forward. No Qt here, so it can be tested on its own.
"""
import re
import shutil
from pathlib import Path

import units

LOCK = Path("/var/lib/pacman/db.lck")
SPARE = 300 * 1000 ** 2        # always leave this much free
AUR_NEEDS = 2 * 1000 ** 3      # building needs room that cannot be known beforehand
SYSTEM_NEEDS = 3 * 1000 ** 3   # a whole-system update downloads and unpacks a lot

# (percent, stage, text that shows it has been reached)
MARKS = (
    (5, "Checking", r"resolving dependencies|looking for conflicting|Synchroni[sz]ing|Looking for matches"),
    (12, "Downloading", r"Retrieving packages|Retrieving sources|Downloading source|-> Cloning|-> Downloading"),
    (46, "Checking the download", r"checking keyring|checking package integrity|Validating source|Verifying source"),
    (50, "Building from source", r"==> Making package|Extracting sources|Starting prepare\(\)|Starting build\(\)"),
    (62, "Packaging", r"Entering fakeroot|Starting package\(\)|Creating package|Finished making"),
    (68, "Installing", r"Processing package changes|^installing \S|^upgrading \S|^removing \S|^reinstalling \S"),
    (92, "Finishing", r"Running post-transaction hooks|Arming ConditionNeedsUpdate|Changes complete"),
)


class Tracker:
    def __init__(self, action=""):
        self.percent = 2
        self.stage = "Removing" if action == "remove" else "Starting"
        self.action = action
        self.expected = 0     # packages pacman said it would fetch
        self.fetched = set()
        self.rest = ""        # an unfinished line

    def reach(self, percent, stage):
        if percent >= self.percent:  # never backwards: yay goes through these once per dependency
            self.percent, self.stage = percent, stage

    def feed(self, text):
        *lines, self.rest = (self.rest + text.replace("\r", "\n")).split("\n")
        for line in lines:
            self.line(line.strip())
        return self.percent, self.stage

    def line(self, line):
        listed = re.match(r"Packages \((\d+)\)", line)
        if listed:
            self.expected, self.fetched = int(listed.group(1)), set()
            return
        fetching = re.match(r"(\S+) downloading\.\.\.$", line) or re.match(r"downloading (\S+?)(\.\.\.)?$", line)
        if fetching:
            self.fetched.add(fetching.group(1))
            total = max(self.expected, len(self.fetched))
            name = re.sub(r"-[^-]+-[^-]+-(x86_64|any)$", "", fetching.group(1))
            self.reach(12 + int(32 * (len(self.fetched) - 1) / total), f"Downloading {name} ({len(self.fetched)} of {total})")
            return
        count = re.match(r"\(\s*(\d+)/(\d+)\) (installing|upgrading|removing|reinstalling) (\S+)", line)
        if count:  # "(3/7) installing foo"
            done, total = int(count.group(1)), max(1, int(count.group(2)))
            self.reach(68 + int(22 * done / total), f"{count.group(3).capitalize()} {count.group(4)} ({done} of {total})")
            return
        share = re.search(r"(\d{1,3})%", line)
        if share and line.startswith(("Installing", "Updating", "Downloading")):  # flatpak
            self.reach(12 + int(0.75 * min(100, int(share.group(1)))), "Downloading and installing")
        for percent, stage, words in MARKS:
            if re.search(words, line):
                if self.action == "remove" and stage == "Installing":
                    stage = "Removing"
                self.reach(percent, stage)


# (words in the output, title, what to do)
ERRORS = (
    (("no space left", "not enough free disk space", "too full", "disk quota", "not enough storage"),
     "Not enough storage", "Free some space, for example by removing apps you do not use, then try again."),
    (("unable to lock database", "db.lck"), "Another install is running",
     "Wait for it to finish. If nothing else is installing, restart the computer and try again."),
    (("could not resolve", "failed retrieving", "failed to retrieve", "could not connect", "failed to download",
      "download library error", "connection timed out", "unable to access", "network is unreachable"),
     "The download failed", "Check your internet connection and try again. The Arch archive can also be slow."),
    (("target not found", "no aur package found", "nothing matches", "could not find all required"),
     "Package not found", "Press “Refresh lists” and try again. It may no longer be offered."),
    (("invalid or corrupted package", "pgp signature", "signature from", "unknown public key", "validity check"),
     "The package could not be verified", "Its signature or checksum did not match, so it was not installed."),
    (("breaks dependency", "required by"), "Other software needs it",
     "It cannot be removed on its own, because something else depends on it."),
    (("are in conflict", "conflicting files", "exists in filesystem", "conflicting dependencies"),
     "It conflicts with something installed", "Remove the other package first, or choose a different one."),
    (("a failure occurred in", "failed to build", "makepkg", "==> error"), "The build failed",
     "This AUR package did not compile. It may be out of date; the details show where it stopped."),
    (("not authorized", "permission denied", "request dismissed"), "Permission was not given",
     "Nothing was changed. Try again and choose Allow."),
)


def explain(output, code=1):
    """(title, what to do, the line that says why) for a change that failed."""
    if code in (126, 127):
        return "Permission was not given", "Nothing was changed. Try again and choose Allow.", ""
    lines = [line.strip() for line in output.splitlines() if line.strip() and not line.startswith("$ ")]
    for words, title, advice in ERRORS:
        for line in reversed(lines):
            if any(word in line.lower() for word in words):
                return title, advice, line[:300]
    why = next((line for line in reversed(lines) if line.lower().startswith("error")), lines[-1] if lines else "")
    return "It did not work", "The details show what happened.", why[:300]


def needed_for(source, name, output):
    """Bytes an install needs (download and unpacked, with everything it pulls in), or 0 if unknown.
    `output` runs a command and returns what it printed."""
    if source == "aur":
        return AUR_NEEDS
    if source != "arch":
        return 0
    listed = output("pacman", "-Sp", "--needed", "--print-format", "%n %s", "--", name).split("\n")
    packages = [parts for parts in (line.split() for line in listed) if len(parts) == 2 and parts[1].isdigit()]
    if not packages:
        return 0
    download = sum(int(size) for _, size in packages)
    info = output("pacman", "-Si", "--", *[p for p, _ in packages])
    unpacked = sum(units.parse(value) for value in re.findall(r"^Installed Size\s*:\s*(.+)$", info, re.M))
    return download + unpacked


def blocker(action, source, name, output, unit="MB"):
    """(title, text) if the change should not even be started, otherwise None."""
    if source in ("arch", "aur", "kalos") and LOCK.exists():
        return ("Another install is running",
                "Wait for it to finish. If nothing else is installing, restart the computer and try again.")
    if action not in ("install", "update"):
        return None
    folder = Path.home() if source in ("flathub", "aur") else Path("/")
    free = shutil.disk_usage(folder).free
    needed = SYSTEM_NEEDS if source == "kalos" else needed_for(source, name, output)
    if (needed and free < needed + SPARE) or free < SPARE:
        about = "Building it needs at least" if source == "aur" else "It needs about"
        return ("Not enough storage", f"{about} {units.text(needed + SPARE, unit)}, and {units.text(free, unit)} "
                "is free. Remove apps you do not use, then try again.")
    return None
