"""What is installed, what has been released, and whether that is newer. No Qt.

A release is a GitHub release made by .github/workflows/release.yml: release.json plus a pacman
repository with KalOS's own files (kalos-system).
"""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = "https://github.com/Kalmai221/KalOS/releases"
# The variables are for testing. pkexec clears them, so another user cannot redirect an update.
LATEST = os.environ.get("KALOS_UPDATE_URL", f"{PROJECT}/latest/download")
RELEASE = Path("/usr/share/kalos/release.json")      # this system's version
PACKAGES = Path("/usr/share/kalos/packages.list")    # what that version added to Arch
STATE = Path("/var/lib/kalos")
UNFINISHED = STATE / "updating-from"    # there while an update is not complete
PLAN = STATE / "update-plan.json"       # downloaded, waiting for a restart (or between two)
RESULT = STATE / "update-result.json"   # how the last restart-time update went

VERSION = re.compile(r"\d+(\.\d+){1,3}")
SNAPSHOT = re.compile(r"\d{4}/\d\d/\d\d")
PACKAGE = re.compile(r"[a-z0-9@_+][a-z0-9@._+-]*")


class Problem(Exception):
    pass


def live():
    return Path("/run/archiso").exists()


def installed():
    """(version, snapshot) of this system; empty strings if unknown."""
    version, snapshot = recorded()
    try:  # an update that did not finish still counts as the version before it, so it is offered again
        before = UNFINISHED.read_text(encoding="utf-8").strip()
    except OSError:
        return version, snapshot
    return (before if numbers(before) else version), snapshot


def recorded():
    """What the installed files say they are."""
    try:
        data = json.loads(RELEASE.read_text(encoding="utf-8"))
        return str(data["version"]), str(data["snapshot"])
    except (OSError, ValueError, KeyError):
        pass
    try:  # systems from before release.json
        text = Path("/etc/os-release").read_text(encoding="utf-8")
    except OSError:
        return "", ""
    version = re.search(r'^VERSION_ID="?([\d.]+)', text, re.M)
    snapshot = re.search(r"^BUILD_ID=snapshot-(\d{4})-(\d\d)-(\d\d)", text, re.M)
    return version.group(1) if version else "", "/".join(snapshot.groups()) if snapshot else ""


def numbers(version):
    return tuple(int(part) for part in version.split(".")) if VERSION.fullmatch(version) else ()


def latest():
    """The newest release, checked field by field, or None if nothing has been published."""
    return fetch(LATEST)


def fetch(folder):
    request = urllib.request.Request(f"{folder}/release.json", headers={"User-Agent": "kalos-update"})
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            data = json.loads(answer.read(200_000))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise Problem(f"The update server answered with error {error.code}.") from error
    except ValueError as error:
        raise Problem("The update information is damaged.") from error
    except OSError as error:
        if isinstance(getattr(error, "reason", None), FileNotFoundError):
            return None
        raise Problem("Could not reach the update server. Check your internet connection.") from error
    try:
        release = {"version": str(data["version"]), "snapshot": str(data["snapshot"]),
                   "notes": str(data.get("notes", ""))[:4000], "packages": [str(p) for p in data.get("packages", [])],
                   "checkpoints": [str(v) for v in data.get("checkpoints", [])]}
    except (KeyError, TypeError, AttributeError) as error:
        raise Problem("The update information is damaged.") from error
    if not (VERSION.fullmatch(release["version"]) and SNAPSHOT.fullmatch(release["snapshot"])
            and all(PACKAGE.fullmatch(name) for name in release["packages"])
            and all(VERSION.fullmatch(v) for v in release["checkpoints"])):
        raise Problem("The update information is damaged.")
    return release


def repository(version):
    return os.environ.get("KALOS_UPDATE_REPO", f"{PROJECT}/download/v{{version}}").replace("{version}", version)


def path_to(release):
    """The releases to install, in order: each checkpoint not yet passed, then the newest."""
    have = numbers(installed()[0])
    between = sorted((v for v in set(release["checkpoints"]) if have < numbers(v) < numbers(release["version"])), key=numbers)
    steps = []
    for version in between:
        step = fetch(repository(version))
        if not step or step["version"] != version:
            raise Problem(f"KalOS {version}, which has to be installed first, is not available.")
        steps.append(step)
    return steps + [release]


def plan():
    """The update waiting for a restart, or None."""
    try:
        found = json.loads(PLAN.read_text(encoding="utf-8"))
        return found if 0 <= found["done"] < len(found["steps"]) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def result():
    try:
        return json.loads(RESULT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def newer(release):
    return bool(release) and numbers(release["version"]) > numbers(installed()[0])


def check():
    """For the app: {version, snapshot, update (a release or None), problem}."""
    version, snapshot = installed()
    state = {"version": version, "snapshot": snapshot, "update": None, "problem": ""}
    try:
        release = latest()
    except Problem as problem:
        state["problem"] = str(problem)
    else:
        if newer(release):
            state["update"] = release
    return state


def added_packages(release):
    """Packages this release has that the installed one did not. Ones the user removed stay removed."""
    try:
        before = set(PACKAGES.read_text(encoding="utf-8").split())
    except OSError:
        return []
    return [name for name in release["packages"] if name not in before]
