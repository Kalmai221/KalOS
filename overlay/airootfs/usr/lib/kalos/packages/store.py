"""The shop window: featured apps, categories, icons and the facts on an app's page.

Categories and apps come from common/catalog.py (the installers use the same list). Icons are taken
from the icon themes on this computer, so browsing needs no downloads.
"""
import json
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import catalog  # noqa: E402

import backend  # noqa: E402
import stats  # noqa: E402
import classify  # noqa: E402

FEATURED = ["microsoft-edge-stable-bin", "spotify", "discord", "visual-studio-code-bin", "steam", "obs-studio"]
# the store's category for each hand-picked app (these are listed first in it)
PICKED = {
    "browsers": ["firefox", "microsoft-edge-stable-bin", "google-chrome", "brave-bin", "zen-browser-bin", "vivaldi",
                 "chromium", "falkon"],
    "communication": ["discord", "telegram-desktop", "signal-desktop", "element-desktop", "slack-desktop", "zoom",
                      "teams-for-linux-bin"],
    "email": ["thunderbird"],
    "editors": ["kate", "visual-studio-code-bin", "code", "zed", "sublime-text-4", "geany", "gnome-text-editor",
                "mousepad", "neovim"],
    "office": ["libreoffice-fresh", "onlyoffice-bin", "okular"],
    "notes": ["obsidian"],
    "music": ["spotify", "elisa", "audacity"],
    "video": ["vlc", "mpv", "haruna", "kdenlive", "obs-studio"],
    "photos": ["gwenview"],
    "graphics": ["gimp", "krita", "inkscape", "blender"],
    "games": ["steam", "heroic-games-launcher-bin", "lutris", "prismlauncher"],
    "security": ["keepassxc"],
    "downloads": ["qbittorrent"],
    "science": ["kcalc"],
    "system": ["filelight", "partitionmanager"],
}
PICKED_IN = {name: key for key, names in PICKED.items() for name in names}
ORDER = ["browsers", "communication", "games", "music", "video", "editors", "office", "notes", "graphics", "photos",
         "email", "development", "terminals", "security", "vpn", "downloads", "files", "system", "emulators",
         "education", "science", "finance", "themes", "fonts", "drivers"]
SHELF = 20  # apps in a row on the front page

_sorted = None  # {category: [(source, name, about, version)]}, once the full lists are read

# where the icon is called something other than the package
ICON_NAMES = {
    "microsoft-edge-stable-bin": "microsoft-edge", "brave-bin": "brave-browser", "zen-browser-bin": "zen-browser",
    "telegram-desktop": "telegram", "element-desktop": "element", "slack-desktop": "slack", "zoom": "Zoom",
    "teams-for-linux-bin": "teams-for-linux", "visual-studio-code-bin": "visual-studio-code", "code": "code-oss",
    "sublime-text-4": "sublime-text", "gnome-text-editor": "org.gnome.TextEditor", "neovim": "nvim",
    "libreoffice-fresh": "libreoffice-startcenter", "onlyoffice-bin": "onlyoffice-desktopeditors",
    "obs-studio": "obs", "heroic-games-launcher-bin": "heroic", "kcalc": "accessories-calculator",
    "prismlauncher": "org.prismlauncher.PrismLauncher", "google-chrome": "google-chrome",
}
ICON_DIRS = (
    Path("/usr/share/icons/Papirus/64x64/apps"), Path("/usr/share/icons/hicolor/scalable/apps"),
    Path("/usr/share/icons/hicolor/128x128/apps"), Path("/usr/share/icons/hicolor/256x256/apps"),
    Path("/usr/share/pixmaps"),
)
_icons = None


def icon_index():
    global _icons
    if _icons is None:
        _icons = {}
        folders = list(ICON_DIRS)
        # pictures that come with the package lists, when they are installed
        folders += sorted(Path("/usr/share/swcatalog/icons").glob("*/128x128"))
        folders += sorted((Path.home() / ".local/share/flatpak/appstream/flathub").glob("*/active/icons/128x128"))
        for folder in folders:
            for path in folder.glob("*") if folder.is_dir() else []:
                if path.suffix in (".svg", ".png"):
                    _icons.setdefault(path.stem.lower(), path.as_uri())
                    if "_" in path.stem:  # appstream pictures are "package_name.png"
                        _icons.setdefault(path.stem.split("_", 1)[0].lower(), path.as_uri())
    return _icons


def icon(name):
    """A file URL for a package or app id, or "" (the window then draws a letter)."""
    index = icon_index()
    tries = [ICON_NAMES.get(name, ""), name]
    for ending in ("-bin", "-git", "-desktop", "-stable-bin", "-appimage"):
        if name.endswith(ending):
            tries.append(name[:-len(ending)])
    if "." in name:  # com.spotify.Client, org.gimp.GIMP
        parts = name.split(".")
        tries += [parts[-1], parts[-2]]
    return next((index[t.lower()] for t in tries if t and t.lower() in index), "")


def title_of(key):
    return next((c["title"] for c in classify.CATEGORIES if c["key"] == key), "")


def entry(package, have_now):
    app = catalog.APPS[package]
    source = "aur" if app["source"] == "aur" else "arch"
    made = backend.item(source, package, title=app["name"], about=app["about"], installed=package in have_now,
                        extra="multilib" if app["source"] == "multilib" else "")
    key = PICKED_IN.get(package, "")
    return dict(made, icon=icon(package), desktop=app["desktop"], category=key, categoryName=title_of(key),
                size=app["size"])


def listed(row, key, have_now):
    """A store entry from one of the sorted rows."""
    source, name, about, version, votes, stale = row
    if name in catalog.APPS:
        made = dict(entry(name, have_now), version=version)
    else:
        made = backend.item(source, name, about=about, version=version, installed=name in have_now)
        made = dict(made, icon=icon(name), desktop="", category=key, categoryName=title_of(key), size=0)
    return dict(made, popularity=stats.share(name), votes=votes, stale=stale)


SORTS = ("installs", "votes", "name")


def order(sort):
    """A sort key for (name, votes)."""
    if sort == "name":
        return lambda name, votes: (name.lower(),)
    if sort == "votes":
        return lambda name, votes: (-votes, -stats.installs(name), name)
    return lambda name, votes: (-stats.installs(name), -votes, name)


def wanted(name, source, stale, only_source, show, hide_stale, have_now):
    if only_source != "all" and source != only_source:
        return False
    if show == "installed" and name not in have_now or show == "new" and name in have_now:
        return False
    return not (hide_stale and stale)


def arrange(results, sort, show, hide_stale, query=""):
    """Filter and sort search and installed results. An exact name stays first."""
    have_now = backend.installed_names()
    key = order(sort)
    exact = query.strip().lower()
    kept = []
    for r in results:
        installed = r["installed"] or r["name"] in have_now
        if show == "installed" and not installed or show == "new" and installed or hide_stale and r.get("stale"):
            continue
        kept.append(dict(r, popularity=stats.share(r["name"])))
    return sorted(kept, key=lambda r: (sort == "installs" and r["name"].lower() != exact,
                                       *key(r["title"] if sort == "name" else r["name"], r.get("votes", 0))))


SORTED_CACHE = Path.home() / ".cache/kalos/store-categories.json"


def stamp():
    """What the sorting was made from: if none of it changed, last time's answer still holds."""
    files = [backend.AUR_CACHE, Path(classify.__file__), Path(__file__)]
    files += sorted(Path("/var/lib/pacman/sync").glob("*.db"))
    return [[str(f), int(f.stat().st_mtime)] for f in files if f.is_file()]


def load():
    """Read every package from the repositories and the AUR and sort the apps into categories.
    Slow the first time (the AUR list is downloaded). Returns a message if something was missing."""
    global _sorted
    counted = stats.load()
    fresh = backend.AUR_CACHE.is_file() and time.time() - backend.AUR_CACHE.stat().st_mtime < 86400
    if fresh:
        try:
            saved = json.loads(SORTED_CACHE.read_text())
            if saved["stamp"] == stamp():
                _sorted = saved["sorted"]
                return saved["problem"]
        except (OSError, ValueError, KeyError):
            pass
    problem = ""
    found = {key: [] for key in classify.KEYS}
    seen = set()
    have_repo = backend.have_databases()
    rows = []
    if have_repo:
        for result in backend.search_arch([], set()):
            rows.append(("arch", result["name"], result["about"], result["version"], 0, False))
    else:
        problem = "Arch packages appear once their lists have downloaded (needs an internet connection)."
    try:
        rows += [("aur", p[0], p[1], p[2], p[3], p[4] or p[5]) for p in backend.aur_list()]
    except Exception as error:
        problem = f"The AUR package list could not be fetched: {error}"
    for row in rows:
        name = row[1]
        if name in seen:
            continue
        key = PICKED_IN.get(name) or classify.category(name, row[2])
        if key:
            seen.add(name)
            found[key].append(row)
    for key, names in PICKED.items():  # hand-picked first, in the order above
        rank = {name: number for number, name in enumerate(names)}
        first = {row[1]: row for row in found[key] if row[1] in rank}
        for name in names:
            first.setdefault(name, ("aur" if catalog.APPS[name]["source"] == "aur" else "arch", name,
                                    catalog.APPS[name]["about"], "", 0, False))
        found[key] = [first[n] for n in names] + [row for row in found[key] if row[1] not in rank]
    _sorted = found
    try:
        SORTED_CACHE.parent.mkdir(parents=True, exist_ok=True)
        SORTED_CACHE.write_text(json.dumps({"stamp": stamp(), "problem": problem, "sorted": found}, separators=(",", ":")))
    except OSError:
        pass  # it only makes the next start slower
    if not counted and not problem:
        problem = "Install numbers could not be fetched, so apps are not sorted by popularity."
    return problem


def rows_of(key):
    if _sorted is not None:
        return _sorted.get(key, [])
    return [("aur" if catalog.APPS[n]["source"] == "aur" else "arch", n, catalog.APPS[n]["about"], "", 0, False)
            for n in PICKED.get(key, [])]


def categories():
    return [{"key": c["key"], "title": c["title"], "tint": c["tint"], "icon": icon(c["symbol"]), "count": len(rows_of(c["key"]))}
            for key in ORDER for c in classify.CATEGORIES if c["key"] == key]


def category(key, query="", count=100, sort="installs", source="all", show="all", hide_stale=False):
    """(the first `count` apps of a category that match, how many match)."""
    have_now = backend.installed_names()
    words = query.lower().split()
    rows = [r for r in rows_of(key) if all(w in r[1].lower() or w in r[2].lower() for w in words)
            and wanted(r[1], r[0], r[5], source, show, hide_stale, have_now)]
    key_of = order(sort)
    rows.sort(key=lambda r: key_of(r[1], r[4]))
    return [listed(r, key, have_now) for r in rows[:count]], len(rows)


def home():
    """[{key, title, apps, total}] — featured first, then each category's most installed apps."""
    have_now = backend.installed_names()
    shelves = [{"key": "", "title": "Featured", "featured": True, "total": 0,
                "apps": [entry(p, have_now) for p in FEATURED if p in catalog.APPS]}]
    key_of = order("installs")
    for key in ORDER:
        rows = rows_of(key)
        if rows:
            top = sorted(rows, key=lambda r: key_of(r[1], r[4]))[:SHELF]
            shelves.append({"key": key, "title": title_of(key), "featured": False, "total": len(rows),
                            "apps": [listed(r, key, have_now) for r in top]})
    return shelves


def decorate(results):
    """Give search results and installed packages their icons and, where we know them, nice names."""
    made = []
    for result in results:
        known = catalog.APPS.get(result["name"])
        named = result.get("iconName", "")  # what the program's own launcher says
        picture = Path(named).as_uri() if named.startswith("/") and Path(named).is_file() else icon(named) if named else ""
        extra = {"icon": picture or icon(result["name"]),
                 "desktop": result.get("desktop") or (known["desktop"] if known else ""),
                 "categoryName": "", "size": 0}
        if known:
            extra["title"] = known["name"]
            extra["categoryName"] = title_of(PICKED_IN.get(result["name"], ""))
        made.append(dict(result, **extra))
    return made


def fields(text):
    found = {}
    for line in text.splitlines():
        if " : " in line or line.rstrip().endswith(" :"):
            name, _, value = line.partition(":")
            found[name.strip()] = value.strip()
    return found


def details(source, name):
    """[(label, value)] for an app's page."""
    if not backend.NAME.fullmatch(name):
        return []
    rows = []
    try:
        if source == "arch":
            data = fields(backend.output("pacman", "-Qi", "--", name) or backend.output("pacman", "-Si", "--", name))
            wanted = (("Description", "About"), ("Version", "Version"), ("Installed Size", "Size on disk"),
                      ("Download Size", "Download"), ("URL", "Website"), ("Licenses", "Licence"), ("Install Date", "Installed on"))
            rows = [(label, data[key]) for key, label in wanted if data.get(key)]
        elif source == "aur":
            url = f"{backend.AUR}/rpc/v5/info?arg[]={urllib.parse.quote(name, safe='')}"
            package = json.loads(backend.fetch(url))["results"][0]
            updated = time.strftime("%d %B %Y", time.localtime(package.get("LastModified", 0)))
            rows = [(label, str(value)) for label, value in (
                ("About", package.get("Description")), ("Version", package.get("Version")),
                ("Looked after by", package.get("Maintainer") or "Nobody (orphaned)"), ("Votes", package.get("NumVotes")),
                ("Updated", updated), ("Website", package.get("URL")),
                ("Licence", ", ".join(package.get("License") or []))) if value not in (None, "")]
        elif source == "flathub":
            text = backend.output("flatpak", "info", name) or backend.output("flatpak", "remote-info", "flathub", name, timeout=90)
            data = fields(text.replace(": ", " : "))
            rows = [(label, data[key]) for key, label in (("Version", "Version"), ("Installed", "Size on disk"),
                                                          ("Download", "Download"), ("License", "Licence")) if data.get(key)]
    except (OSError, ValueError, KeyError, IndexError):
        rows = [("", "The details could not be fetched.")]
    return [{"name": n, "value": v} for n, v in rows]
