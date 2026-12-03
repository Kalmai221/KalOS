"""How many people have each package installed.

Neither Arch nor the AUR publishes download counts. pkgstats.archlinux.de is the Arch project's
opt-in survey: how many of the computers reporting to it have a package installed. It covers
repository and AUR packages alike. The numbers are fetched about once a week and cached.
"""
import json
import time
import urllib.request
from pathlib import Path

URL = "https://pkgstats.archlinux.de/api/packages?limit=10000&offset="
CACHE = Path.home() / ".cache/kalos/pkgstats.json"
WEEK = 7 * 86400

_counts = None  # {name: computers with it installed}
_samples = 0


def fetch():
    counts, samples, offset = {}, 0, 0
    while offset < 60000:
        request = urllib.request.Request(URL + str(offset), headers={"User-Agent": "kalos-packages"})
        with urllib.request.urlopen(request, timeout=60) as answer:
            data = json.load(answer)
        for package in data.get("packagePopularities", []):
            counts[package["name"]] = package["count"]
            samples = max(samples, package.get("samples", 0))
        offset += 10000
        if offset >= data.get("total", 0):
            break
    if not counts:
        raise ValueError("no statistics")
    return {"counts": counts, "samples": samples}


def load():
    """Fill the numbers from the cache or the service. Without them, everything counts as 0."""
    global _counts, _samples
    try:
        fresh = CACHE.is_file() and time.time() - CACHE.stat().st_mtime < WEEK
        if not fresh:
            try:
                data = fetch()
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                CACHE.write_text(json.dumps(data, separators=(",", ":")))
            except (OSError, ValueError, KeyError):
                if not CACHE.is_file():
                    raise
        data = json.loads(CACHE.read_text())
        _counts, _samples = data["counts"], data["samples"]
        return True
    except (OSError, ValueError, KeyError):
        _counts, _samples = {}, 0
        return False


def installs(name):
    return (_counts or {}).get(name, 0)


def share(name):
    """"on 17% of PCs", or "" when it is not known."""
    count = installs(name)
    if not count or not _samples:
        return ""
    percent = 100 * count / _samples
    return f"on {percent:.0f}% of PCs" if percent >= 1 else f"on {count} PCs"
