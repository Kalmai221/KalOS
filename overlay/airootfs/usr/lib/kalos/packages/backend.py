"""KalOS Packages: one place for the Arch repositories (pacman), the AUR (yay) and Flathub.

Searching and listing happen here. Changes are returned as command lines for the window to run, so
their output can be shown. Names are checked and passed as separate arguments, never through a shell.

KalOS is pinned to one day of the Arch archive, so this never upgrades repository packages one by
one: the whole system moves together when KalOS moves its snapshot date.
"""
import gzip
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

SOURCES = ("arch", "aur", "flathub")
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
AUR = "https://aur.archlinux.org"
NAME = re.compile(r"[A-Za-z0-9@_+][A-Za-z0-9@._+-]{0,127}")
LIMIT = 60  # results per source

# Removing one of these would break the system or KalOS itself.
PROTECTED = {
    "base", "linux", "linux-firmware", "pacman", "sudo", "systemd", "glibc", "bash", "mkinitcpio",
    "networkmanager", "plasma-desktop", "plasma-workspace", "kwin", "sddm", "polkit", "python", "pyside6",
    "qt6-declarative", "python-gobject", "konsole", "pipewire", "wireplumber", "yay-bin", "yay", "flatpak",
}


def have(program):
    return shutil.which(program) is not None


def output(*command, timeout=60):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              env={"LC_ALL": "C.UTF-8", "PATH": "/usr/local/bin:/usr/bin", "HOME": str(Path.home())})
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def fetch(url, timeout=25):
    request = urllib.request.Request(url, headers={"User-Agent": "kalos-packages"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read(2_000_000).decode("utf-8", errors="replace")


def item(source, name, title="", about="", version="", installed=False, extra=""):
    return {"source": source, "name": name, "title": title or name, "about": about or "", "version": version,
            "installed": installed, "extra": extra, "protected": source != "flathub" and name in PROTECTED}


def snapshot():
    """The day the repositories are pinned to, from the mirror list."""
    try:
        found = re.search(r"archive\.archlinux\.org/repos/(\d{4}/\d\d/\d\d)", Path("/etc/pacman.d/mirrorlist").read_text())
    except OSError:
        return ""
    return found.group(1).replace("/", "-") if found else ""


def installed_names():
    return {line.split()[0] for line in output("pacman", "-Q").splitlines() if line}


# ---------------------------------------------------------------- what is available

LOCK_FILE = Path("/var/lib/pacman/db.lck")  # there while pacman is writing


def have_databases():
    return any(Path("/var/lib/pacman/sync").glob("*.db"))


def search_arch(words, have_now):
    results = []
    lines = output("pacman", "-Ss", "--", *words, timeout=120).splitlines()
    for head, about in zip(lines[::2], lines[1::2]):
        found = re.match(r"(\S+)/(\S+) (\S+)(.*)", head)
        if found:
            repo, name, version = found.group(1), found.group(2), found.group(3)
            results.append(item("arch", name, about=about.strip(), version=version,
                                installed=name in have_now, extra=repo))
    return results


def search_aur(words, have_now):
    # the AUR searches one word; the others narrow the answer down here
    longest = max(words, key=len)
    if len(longest) < 2:
        return []
    data = json.loads(fetch(f"{AUR}/rpc/v5/search/{urllib.parse.quote(longest, safe='')}"))
    results = []
    for package in data.get("results", []):
        text = f"{package['Name']} {package.get('Description') or ''}".lower()
        if all(w.lower() in text for w in words):
            old = "orphaned" if not package.get("Maintainer") else ""
            flagged = "flagged out of date" if package.get("OutOfDate") else ""
            note = ", ".join(x for x in (f"{package.get('NumVotes', 0)} votes", old, flagged) if x)
            made = item("aur", package["Name"], about=package.get("Description"), version=package["Version"],
                        installed=package["Name"] in have_now, extra=note)
            results.append((package.get("Popularity", 0),
                            dict(made, votes=package.get("NumVotes", 0), stale=bool(old or flagged))))
    return [r for _, r in sorted(results, key=lambda pair: -pair[0])]


def flathub_ready():
    return have("flatpak") and "flathub" in output("flatpak", "remotes", "--columns=name").split()


def flatpaks_installed():
    """{application id: (name, version, "user" or "system")}"""
    found = {}
    for line in output("flatpak", "list", "--app", "--columns=application,name,version,installation").splitlines():
        parts = line.split("\t")
        if len(parts) >= 4:
            found[parts[0]] = (parts[1], parts[2], parts[3])
    return found


def search_flathub(words, installed):
    results = []
    for line in output("flatpak", "search", "--columns=application,name,description,version", " ".join(words), timeout=120).splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and NAME.fullmatch(parts[0]):
            results.append(item("flathub", parts[0], title=parts[1], about=parts[2],
                                version=parts[3] if len(parts) > 3 else "", installed=parts[0] in installed,
                                extra=installed.get(parts[0], ("", "", ""))[2]))
    return results


def search(query, source="all"):
    """(results, problems). Exact and starting-with names come first."""
    words = [w for w in query.split() if not w.startswith("-")][:5]
    if not words:
        return [], []
    results, problems = [], []
    have_now = installed_names()
    if source in ("all", "arch"):
        if have_databases():
            results += search_arch(words, have_now)[:LIMIT * 3]
        else:
            problems.append("Arch’s package lists are still downloading. They need an internet connection.")
    if source in ("all", "aur"):
        try:
            results += search_aur(words, have_now)[:LIMIT]
        except (OSError, ValueError):
            problems.append("The AUR could not be reached.")
    if source in ("all", "flathub"):
        if flathub_ready():
            results += search_flathub(words, flatpaks_installed())[:LIMIT]
        elif source == "flathub":
            problems.append("Flathub is not switched on yet.")
    wanted = words[0].lower()

    def match(r):
        title, name = r["title"].lower(), r["name"].lower()
        return 0 if wanted in (title, name) else 1 if title.startswith(wanted) or name.startswith(wanted) else             2 if wanted in title or wanted in name else 3
    # how far down its own source's list each result is, so the sources take turns
    place, count = {}, {}
    for r in sorted(results, key=match):
        key = (match(r), r["source"])
        place[id(r)] = count[key] = count.get(key, -1) + 1
    return sorted(results, key=lambda r: (match(r), place[id(r)], SOURCES.index(r["source"])))[:LIMIT * 2], problems


# ---------------------------------------------------------------- the whole of the AUR

AUR_LIST = AUR + "/packages-meta-v1.json.gz"  # every package, published by the AUR for tools like this
AUR_CACHE = Path.home() / ".cache/kalos/aur-packages.json.gz"
AUR_PAGE = 100  # how many apps a category page adds at a time
_aur = None  # [(name, description, version, votes, orphaned, out of date)], most popular first


def aur_list():
    """Every AUR package. The list is downloaded at most once a day and kept in the cache."""
    global _aur
    if _aur is not None:
        return _aur
    fresh = AUR_CACHE.is_file() and time.time() - AUR_CACHE.stat().st_mtime < 86400
    if not fresh:
        try:
            request = urllib.request.Request(AUR_LIST, headers={"User-Agent": "kalos-packages"})
            with urllib.request.urlopen(request, timeout=120) as answer:
                data = answer.read(80_000_000)
            AUR_CACHE.parent.mkdir(parents=True, exist_ok=True)
            part = AUR_CACHE.with_suffix(".part")
            part.write_bytes(data)
            part.replace(AUR_CACHE)
        except OSError:
            if not AUR_CACHE.is_file():
                raise  # nothing to show; an older copy is better than nothing
    packages = json.loads(gzip.decompress(AUR_CACHE.read_bytes()))
    packages.sort(key=lambda p: (-(p.get("Popularity") or 0), p["Name"]))
    _aur = [(p["Name"], p.get("Description") or "", p.get("Version") or "", p.get("NumVotes") or 0,
             not p.get("Maintainer"), bool(p.get("OutOfDate"))) for p in packages if NAME.fullmatch(p["Name"])]
    return _aur


# ---------------------------------------------------------------- what is here

def menu_programs():
    """{package: (name, icon name, launcher file)} for everything the app menu shows.
    Libraries and system parts have no launcher, so they are left out."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "launcher"))
    import apps  # the launcher's own list, so both agree on what counts as a program
    owners = file_owners()
    found = {}
    for app in sorted(apps.applications().values(), key=lambda a: (len(a["id"]), a["id"])):
        owner = owners.get(app["path"].lstrip("/"))  # KalOS's own apps and Flathub's belong to no package
        if owner:
            found.setdefault(owner, (app["name"], app["icon"], app["id"]))
    return found


def file_owners():
    """{launcher file: package} from pacman's own records, read in one pass."""
    owners = {}
    for listing in Path("/var/lib/pacman/local").glob("*/files"):
        package = listing.parent.name.rsplit("-", 2)[0]
        try:
            for line in listing.read_text(errors="replace").splitlines():
                if line.endswith(".desktop") and "/applications/" in line:
                    owners[line] = package
        except OSError:
            pass
    return owners


def installed(source="all"):
    """The programs on this computer."""
    results = []
    programs = menu_programs()
    foreign = {line.split()[0] for line in output("pacman", "-Qm").splitlines() if line}
    wanted = [p for p in programs if source in ("all", "aur" if p in foreign else "arch")]
    info = output("pacman", "-Qi", "--", *wanted) if wanted else ""
    for block in info.split("\n\n"):
        fields = dict(re.findall(r"^(Name|Version|Description|Installed Size)\s*: (.*)$", block, re.M))
        name = fields.get("Name")
        if name not in programs:
            continue
        title, icon_name, launcher = programs[name]
        entry = item("aur" if name in foreign else "arch", name, title=title, about=fields.get("Description"),
                     version=fields.get("Version", ""), installed=True, extra=fields.get("Installed Size", ""))
        results.append(dict(entry, desktop=launcher, iconName=icon_name))
    if source in ("all", "flathub") and have("flatpak"):
        for app, (title, version, scope) in flatpaks_installed().items():
            results.append(dict(item("flathub", app, title=title, version=version, installed=True, extra=scope),
                                desktop=f"{app}.desktop"))
    return sorted(results, key=lambda r: r["title"].lower())


def updates():
    """AUR and Flathub updates. Repository packages move with the KalOS snapshot."""
    results, problems = [], []
    if have("yay"):
        for line in output("yay", "-Qua", timeout=180).splitlines():
            found = re.match(r"\s*(\S+) (\S+) -> (\S+)", line)
            if found:
                results.append(item("aur", found.group(1), about=f"{found.group(2)}  →  {found.group(3)}",
                                    version=found.group(3), installed=True))
    if flathub_ready():
        have_now = flatpaks_installed()
        for line in output("flatpak", "remote-ls", "--updates", "--app", "--columns=application,version", timeout=180).splitlines():
            parts = line.split("\t")
            if parts[0] in have_now:
                title, version, scope = have_now[parts[0]]
                new = parts[1] if len(parts) > 1 else ""
                results.append(item("flathub", parts[0], title=title, about=f"{version}  →  {new}".strip(),
                                    version=new, installed=True, extra=scope))
    return results, problems


def build_script(name):
    """The PKGBUILD of an AUR package, for reading before it is run."""
    if not NAME.fullmatch(name):
        return ""
    try:
        data = json.loads(fetch(f"{AUR}/rpc/v5/info?arg[]={urllib.parse.quote(name, safe='')}"))
        base = data["results"][0].get("PackageBase", name)
        text = fetch(f"{AUR}/cgit/aur.git/plain/PKGBUILD?h={urllib.parse.quote(base, safe='')}")
    except (OSError, ValueError, KeyError, IndexError):
        return ""
    return text[:60000]


# ---------------------------------------------------------------- changes, as commands

def prerequisite(action, source):
    """A command that has to succeed first, or None. AUR packages need the build tools, which are
    not on the image."""
    if source == "aur" and action in ("install", "update") and not output("pacman", "-Q", "base-devel"):
        return ["/usr/bin/pkexec", "/usr/bin/pacman", "-Sy", "--noconfirm", "--needed", "--", "base-devel"]
    return None

PKEXEC = "/usr/bin/pkexec"
# line by line even into a pipe, so the progress bar hears about each step as it happens
PACMAN = [PKEXEC, "/usr/bin/stdbuf", "-oL", "-eL", "/usr/bin/pacman"]
YAY = ["yay", "--sudo", PKEXEC, "--noconfirm", "--answerclean", "None", "--answerdiff", "None",
       "--answeredit", "None", "--removemake", "--cleanafter"]


def command(action, source="", name="", scope="user"):
    """The command line for a change, or None if it is not allowed."""
    if action == "refresh":
        return PACMAN + ["-Sy", "--noconfirm"]
    if action == "enable-flathub":
        return ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub", FLATHUB] if have("flatpak") else None
    if source not in SOURCES or not NAME.fullmatch(name):
        return None
    if source == "flathub":
        if not have("flatpak"):
            return None
        where = "--system" if scope == "system" else "--user"
        return {"install": ["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", name],
                "update": ["flatpak", "update", where, "-y", "--noninteractive", name],
                "remove": ["flatpak", "uninstall", where, "-y", "--noninteractive", name]}.get(action)
    if action == "remove":
        return None if name in PROTECTED else PACMAN + ["-Rns", "--noconfirm", "--", name]
    if action not in ("install", "update"):
        return None
    if source == "arch" and name == "steam":  # lives in the 32-bit repository, switched on as needed
        return [PKEXEC, "/usr/bin/python", "/usr/lib/kalos/settings/admin.py", "multilib", name]
    if source == "arch":
        # -y is safe here: the mirror is one fixed day, so refreshing cannot cause a partial upgrade
        return PACMAN + ["-Sy", "--noconfirm", "--needed", "--", name]
    return YAY + ["-S", "--needed", "--", name] if have("yay") else None
