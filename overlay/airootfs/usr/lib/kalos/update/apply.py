"""Updates KalOS. Run as root.

    apply.py prepare   (from Settings, in the desktop) download everything and arrange for the next
                       restart to install it. Nothing that is installed changes, except Arch's keys.
    apply.py offline   (at that restart, by kalos-offline-update.service, before any desktop)
                       install one step. If there are more, it arranges another restart.

What to install comes only from the project's releases. The whole system moves to a release's Arch
snapshot at once. A release can name "checkpoints": versions that must be installed, and restarted
into, before anything later; a system behind them goes through each in turn. The steps of a release
run around its upgrade; until its "before" steps have worked, a failure puts the old snapshot back.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import core

MIRRORS = Path("/etc/pacman.d/mirrorlist")
CONFIG = Path("/etc/pacman.conf")
CACHE = Path("/var/cache/pacman/pkg")
SYNC = Path("/var/lib/pacman/sync")
LOCAL = Path("/var/lib/pacman/local")
DOWNLOADS = core.STATE / "download"   # a package database per step, apart from the system's
LINK = Path("/system-update")         # systemd: boot into the update instead of the desktop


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


def configure(version, mirrorlist=None):
    """(without, with) copies of pacman.conf: the second also has this release's repository."""
    text = re.sub(r"\n\[kalos\][^\[]*", "\n", CONFIG.read_text())
    if mirrorlist:
        text = text.replace(str(MIRRORS.as_posix()), str(mirrorlist))
    made = []
    for extra in ("", f"\n[kalos]\nSigLevel = Optional TrustAll\nServer = {core.repository(version)}\n"):
        handle, path = tempfile.mkstemp(prefix="kalos-pacman-", suffix=".conf")
        with os.fdopen(handle, "w") as file:
            file.write(text + extra)
        made.append(path)
    return made


def server(snapshot):
    return f"Server = https://archive.archlinux.org/repos/{snapshot}/$repo/os/$arch\n"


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


def own_packages():
    return [name for name in ("yay-bin",) if is_installed(name)]


def cached(name, config):
    """The downloaded file of a KalOS package. pacman -S would ask the server again even so (these
    packages are not signed), and a restart must not depend on the network: install the file."""
    listed = subprocess.run(["pacman", "--config", config, "-Sp", "--print-format", "%n %f", f"kalos/{name}"],
                            capture_output=True, text=True)
    for line in listed.stdout.splitlines():
        found, _, filename = line.partition(" ")
        if found == name and (CACHE / filename).is_file():
            return str(CACHE / filename)
    raise core.Problem(f"The downloaded {name} package is missing.")


def download(release, first):
    """Everything one step needs, into pacman's cache, with a database of its own: the system's is
    not touched, so installing something before the restart stays safe."""
    folder = DOWNLOADS / release["version"]
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / "local").symlink_to(LOCAL)
    mirrors = folder / "mirrorlist"
    mirrors.write_text(server(release["snapshot"]))
    plain, full = configure(release["version"], mirrors)
    database = ["--dbpath", str(folder)]
    try:
        pacman(*database, "-Syy", config=full)
        if first:
            pacman(*database, "-S", "--needed", "archlinux-keyring", config=full)
        pacman(*database, "-Suw", config=plain)
        own = [f"kalos/{name}" for name in own_packages()]
        pacman(*database, "-Sw", "kalos/kalos-system", *own, *core.added_packages(release), config=full)
    finally:
        os.unlink(plain)
        os.unlink(full)


def prepare():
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
    steps = core.path_to(release)
    say(f"Downloading KalOS {release['version']}; nothing is changed yet")
    for number, step in enumerate(steps):
        if len(steps) > 1:
            say(f"Part {number + 1} of {len(steps)}: KalOS {step['version']}")
        download(step, number == 0)
    core.STATE.mkdir(parents=True, exist_ok=True)
    core.PLAN.write_text(json.dumps({"from": version, "steps": steps, "done": 0}))
    core.RESULT.unlink(missing_ok=True)
    arm()
    say(f"KalOS {release['version']} is downloaded. Restart to install it.")


def arm():
    LINK.unlink(missing_ok=True)
    LINK.symlink_to(core.STATE)


def swap_databases(folder):
    for file in (folder / "sync").glob("*"):
        shutil.copy2(file, SYNC / file.name)


def install(release):
    """One step, from what is already downloaded."""
    version = core.installed()[0]
    say(f"Installing KalOS {release['version']} (packages of {release['snapshot']})")
    added = core.added_packages(release)
    own = own_packages()
    folder = DOWNLOADS / release["version"]
    if not (folder / "sync").is_dir():
        raise core.Problem("The downloaded update is missing.")
    old_mirrors = MIRRORS.read_text()
    kept = Path(tempfile.mkdtemp(prefix="kalos-sync-"))
    shutil.copytree(SYNC, kept / "sync")
    plain, config = configure(release["version"])
    try:
        try:
            MIRRORS.write_text(server(release["snapshot"]))
            swap_databases(folder)
            steps_before(version, release["version"])
        except BaseException:
            say("Putting the old package snapshot back")
            MIRRORS.write_text(old_mirrors)
            swap_databases(kept)
            raise
        core.UNFINISHED.parent.mkdir(parents=True, exist_ok=True)
        if not core.UNFINISHED.exists():
            core.UNFINISHED.write_text(version)
        pacman("-Su", config=plain)  # without the KalOS repository: kalos-system is installed on its own below
        if added:
            pacman("-S", "--needed", *added, config=plain)
        if own:
            pacman("-U", "--needed", *[cached(name, config) for name in own])
        # The first update takes over files the ISO put in place without a package.
        pacman("-U", "--overwrite", "*", cached("kalos-system", config))
        stamp(release)
        run_steps(Path(__file__).parent, "after", version, release["version"])  # the new copy, now in place
        core.UNFINISHED.unlink(missing_ok=True)
    finally:
        os.unlink(plain)
        os.unlink(config)
        shutil.rmtree(kept, ignore_errors=True)


def finish(ok, version, why=""):
    core.RESULT.write_text(json.dumps({"ok": ok, "version": version, "why": why}))
    core.RESULT.chmod(0o644)
    core.PLAN.unlink(missing_ok=True)
    shutil.rmtree(DOWNLOADS, ignore_errors=True)


def offline():
    LINK.unlink(missing_ok=True)  # first of all: whatever happens, the next boot is not stuck here
    plan = core.plan()
    if not plan:
        raise core.Problem("There is no update waiting.")
    step = plan["steps"][plan["done"]]
    try:
        install(step)
    except BaseException as error:
        finish(False, step["version"], str(error) or "It was interrupted.")
        raise
    plan["done"] += 1
    if plan["done"] < len(plan["steps"]):
        core.PLAN.write_text(json.dumps(plan))
        arm()
        say("Restarting to continue")
    else:
        finish(True, step["version"])
        say(f"KalOS {step['version']} is installed")


def main():
    modes = {"prepare": prepare, "offline": offline}
    mode = sys.argv[1] if len(sys.argv) == 2 else "prepare"
    try:
        if mode not in modes:
            raise core.Problem("Unknown request.")
        modes[mode]()
    except (core.Problem, OSError) as problem:
        print(f"error: {problem}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
