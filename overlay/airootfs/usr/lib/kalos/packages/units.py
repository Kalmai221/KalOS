"""Sizes, in MB (1000s) or MiB (1024s), and the app's saved settings."""
import json
import re
from pathlib import Path

UNITS = ("MB", "MiB", "both")
CONFIG = Path.home() / ".config/kalos-packages.json"
DEFAULTS = {"units": "MB", "sort": "installs", "hideStale": False, "popularity": True}

_SIZE = re.compile(r"^\s*([\d.,]+)\s*([KMGT]?)(i?)B\s*$", re.I)


def parse(value):
    """Bytes in "12.34 MiB" (1024s) or "1.2 GB" (1000s); 0 if it is not a size."""
    found = _SIZE.match(value or "")
    if not found:
        return 0
    number, scale, binary = found.groups()
    try:
        number = float(number.replace(",", "."))
    except ValueError:
        return 0
    return int(number * (1024 if binary else 1000) ** " KMGT".index(scale.upper() or " "))


def _one(size, base, marker):
    for power, letter in ((3, "G"), (2, "M"), (1, "K")):
        if size >= base ** power:
            amount = size / base ** power
            return f"{amount:.{0 if amount >= 100 else 1 if amount >= 10 else 2}f} {letter}{marker}B"
    return f"{size} B"


def text(size, unit="MB"):
    if unit == "MiB":
        return _one(size, 1024, "i")
    if unit == "both":
        return f"{_one(size, 1000, '')} ({_one(size, 1024, 'i')})"
    return _one(size, 1000, "")


def convert(value, unit="MB"):
    """A size written by pacman or flatpak, in the chosen unit. Anything else is returned unchanged."""
    size = parse(value)
    return text(size, unit) if size or _SIZE.match(value or "") else value


def load():
    try:
        saved = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        saved = {}
    result = {key: saved.get(key, default) for key, default in DEFAULTS.items()}
    if result["units"] not in UNITS:
        result["units"] = "MB"
    return result


def save(settings):
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(settings))
    except OSError:
        pass
