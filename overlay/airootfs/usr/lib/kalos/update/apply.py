"""Updates KalOS to the newest release. Run as root:  pkexec python -u /usr/lib/kalos/update/apply.py

It takes no arguments: what to install comes only from the project's releases. The whole system
moves to the release's Arch snapshot at once. Everything is downloaded before anything changes;
then the release's "before" steps run, and until they have worked a failure puts the old snapshot
back.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import core

MIRRORS = Path("/etc/pacman.d/mirrorlist")
CONFIG = Path("/etc/pacman.conf")
CACHE = Path("/var/cache/pacman/pkg")


def say(text):
    print(f"==> {text}", flush=True)


def pacman(*arguments, config=None):
    command = ["stdbuf", "-oL", "-eL", "pacman", "--noconfirm"]
    if config:
        command += ["--config", config]
    command += arguments
    print("$ " + " ".join(command[3:]), flush=True)
    if subprocess.run(command).returncode:
        raise core.Problem("pacman could not finish.")


def is_installed(name):
    return subprocess.run(["pacman", "-Qq", name], capture_output=True).returncode == 0


def with_kalos_repository(version):
    """A copy of pacman.conf that also has this release's repository."""
    text = re.sub(r"\n\[kalos\][^\[]*", "\n", CONFIG.read_text())
    text += f"\n[kalos]\nSigLevel = Optional TrustAll\nServer = {core.repository(version)}\n"
    handle, path = tempfile.mkstemp(prefix="kalos-pacman-", suffix=".conf")
    with os.fdopen(handle, "w") as file:
        file.write(text)
    return path


def run_steps(folder, when, old, new):
    """steps.py of the new release, found in `folder` (the system's /usr/lib or an unpacked copy)."""
    if subprocess.run(["python", "-B", "-u", str(folder / "steps.py"), when, old, new]).returncode:
        raise core.Problem("A step of the update failed. Run the update again.")


def steps_before(old, new):
    """What the new release wants done while the packages are still the old ones. They are inside
    its package, which has been downloaded but not installed."""
    packages = sorted(CACHE.glob(f"kalos-system-{new}-*.pkg.tar.zst"))
    if not packages:
        raise core.Problem("The downloaded KalOS package is missing.")
    with tempfile.TemporaryDirectory(prefix="kalos-steps-") as folder:
        unpack = ["bsdtar", "-xf", str(packages[-1]), "-C", folder, "usr/lib/kalos/update"]
        listed = subprocess.run(["bsdtar", "-tf", str(packages[-1])], capture_output=True, text=True)
        if any(name.startswith("usr/share/kalos/migrations/") for name in listed.stdout.splitlines()):
            unpack.append("usr/share/kalos/migrations")
        if listed.returncode or subprocess.run(unpack).returncode:
            raise core.Problem("The downloaded KalOS package could not be read.")
        run_steps(Path(folder) / "usr/lib/kalos/update", "before", old, new)


def stamp(release):
    """The version shown on the About page."""
    path = Path("/etc/os-release")
    text = path.read_text()
    for key, value in (("VERSION", f'"{release["version"]}"'), ("VERSION_ID", f'"{release["version"]}"'),
                       ("BUILD_ID", "snapshot-" + release["snapshot"].replace("/", "-"))):
        line = f"{key}={value}"
        text, found = re.subn(rf"^{key}=.*$", line, text, flags=re.M)
        if not found:
            text += line + "\n"
    path.write_text(text)


def update():
    if os.geteuid() != 0:
        raise core.Problem("Permission was not given.")
    if core.live() and not os.environ.get("KALOS_UPDATE_TEST"):
        raise core.Problem("The live system cannot be updated. Install KalOS first.")
    release = core.latest()
    if not core.newer(release):
        say("KalOS is already up to date")
        return
    version, snapshot = core.installed()
    if snapshot and release["snapshot"] < snapshot:
        raise core.Problem("That release is older than this system's packages.")
    say(f"Updating to KalOS {release['version']} (packages of {release['snapshot']})")

    added = core.added_packages(release)
    own = [name for name in ("yay-bin",) if is_installed(name)]
    old_mirrors = MIRRORS.read_text()
    config = with_kalos_repository(release["version"])
    try:
        try:
            say("Downloading; nothing is changed yet")
            MIRRORS.write_text(f"Server = https://archive.archlinux.org/repos/{release['snapshot']}/$repo/os/$arch\n")
            pacman("-Syy", config=config)
            pacman("-S", "--needed", "archlinux-keyring", config=config)
            pacman("-Suw")  # without the KalOS repository: kalos-system is installed on its own below
            pacman("-Sw", "--needed", "kalos/kalos-system", *[f"kalos/{name}" for name in own], *added, config=config)
            steps_before(version, release["version"])
        except BaseException:
            say("Putting the old package snapshot back")
            MIRRORS.write_text(old_mirrors)
            subprocess.run(["pacman", "-Syy", "--noconfirm"])
            raise
        say("Installing")
        core.UNFINISHED.parent.mkdir(parents=True, exist_ok=True)
        if not core.UNFINISHED.exists():
            core.UNFINISHED.write_text(version)
        pacman("-Su")
        if added or own:
            pacman("-S", "--needed", *[f"kalos/{name}" for name in own], *added, config=config)
        # The first update takes over files the ISO put in place without a package.
        pacman("-S", "--overwrite", "*", "kalos/kalos-system", config=config)
        stamp(release)
        run_steps(Path(__file__).parent, "after", version, release["version"])  # the new copy, now in place
        core.UNFINISHED.unlink(missing_ok=True)
    finally:
        os.unlink(config)
    say(f"KalOS {release['version']} is installed. Restart to finish.")


def main():
    try:
        update()
    except core.Problem as problem:
        print(f"error: {problem}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
