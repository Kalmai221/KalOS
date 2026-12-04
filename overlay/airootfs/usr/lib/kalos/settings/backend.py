"""Reads and changes system settings for KalOS Settings.

Each page has read_<page>() returning plain data, and set() changes one thing. Only values from
fixed lists, or items the system itself reported, are ever passed to a command (never a shell).
"""
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "control"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import ctl  # noqa: E402  (the Control Center backend: sound, brightness, radios)
import more  # noqa: E402
import system  # noqa: E402
from sysinfo import versions  # noqa: E402

run = ctl.run
WALLPAPERS = Path("/usr/share/wallpapers")
LAYOUTS = {"us": "English (US)", "gb": "English (UK)", "de": "German", "fr": "French",
           "es": "Spanish", "it": "Italian", "pt": "Portuguese", "se": "Swedish"}
CHOICES = {  # key: the values it may take
    "buttons": ("right", "left"),
    "animation": (0.0, 0.5, 1.0, 1.5),
    "titleGradient": (True, False),
    "dockHiding": ("none", "dodgewindows", "autohide"),
    "dockHeight": (44, 48, 56),
    "taskbarAlign": ("center", "left"),
    "dockFloating": (True, False),
    "barFloating": (True, False),
    "clock24": (0, 1, 2),       # 12 hour, as the region does, 24 hour
    "seconds": (True, False),
    "showDate": (True, False),
    "dateFirst": (True, False),
    "dateFormat": ("dddd d MMMM", "ddd d MMM", "d MMMM yyyy", "dd/MM/yyyy", "yyyy-MM-dd"),
    "textSize": (10, 11, 13),
    "weekNumbers": (True, False),
    "screenOff": (0, 5, 10, 15, 30),   # minutes
    "lockAfter": (0, 5, 10, 15, 30),   # minutes
    "lockOnWake": (True, False),
}


def kread(file, groups, key, default=""):
    command = ["kreadconfig6", "--file", file]
    for group in groups:
        command += ["--group", group]
    return run(*command, "--key", key, "--default", str(default))


def kwrite(file, groups, key, value):
    command = ["kwriteconfig6", "--notify", "--file", file]
    for group in groups:
        command += ["--group", group]
    if isinstance(value, bool):
        value = "true" if value else "false"
    run(*command, "--key", key, "--", str(value))


def plasma(script):
    """Run a Plasma layout script and return what it printed."""
    out = run("busctl", "--user", "--json=short", "call", "org.kde.plasmashell", "/PlasmaShell",
              "org.kde.PlasmaShell", "evaluateScript", "s", script)
    try:
        return json.loads(out)["data"][0]
    except (ValueError, KeyError, IndexError):
        return ""


def kwin_reload():
    run("busctl", "--user", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure")


# ---------------------------------------------------------------- appearance

def wallpaper_files():
    own = sorted(WALLPAPERS.glob("kalos*.svg"))
    pictures = Path.home() / "Pictures"
    mine = sorted(p for p in pictures.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")) \
        if pictures.is_dir() else []
    return [str(p) for p in own + mine[:12]]


def read_appearance():
    current = plasma('var d = desktops()[0]; d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];'
                     'print(d.readConfig("Image"))').removeprefix("file://")
    temperature = kread("kwinrc", ["NightColor"], "NightTemperature", 4500)
    return {
        "wallpapers": [{"path": p, "url": Path(p).as_uri()} for p in wallpaper_files()],
        "wallpaper": current,
        "buttons": "left" if "X" in kread("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnLeft", "M") else "right",
        "animation": float(kread("kdeglobals", ["KDE"], "AnimationDurationFactor", 1) or 1),
        "titleGradient": kread("auroraerc", ["org.kalos.decoration"], "AnimateGradient", "true") != "false",
        "night": bool(ctl.prop(*ctl.NIGHT, "enabled")),
        "temperature": int(temperature) if temperature.isdigit() else 4500,
    }


# ---------------------------------------------------------------- dock and top bar

PANELS = """
var out = {};
panels().forEach(function (p) {
    if (p.location == "bottom") {
        out.dockHiding = p.hiding; out.dockHeight = p.height; out.dockFloating = !!p.floating;
        out.taskbarAlign = p.widgets("org.kde.plasma.panelspacer").length > 1 ? "center" : "left";
    }
    if (p.location == "top") out.barFloating = !!p.floating;
});
print(JSON.stringify(out));
"""


def read_dock():
    try:
        return json.loads(plasma(PANELS))
    except ValueError:
        return {}


# Centred means a spacer before the menu and one after the apps; left drops the first.
ALIGN = """
panels().forEach(function (p) {
    if (p.location != "bottom") return;
    var spacers = p.widgets("org.kde.plasma.panelspacer");
    spacers.sort(function (a, b) { return a.index - b.index; });
    if (WANTED == "left" && spacers.length > 1) spacers[0].remove();
    if (WANTED == "center" && spacers.length < 2) p.addWidget("org.kde.plasma.panelspacer").index = 0;
});
"""


def set_panel(key, value):
    if key == "taskbarAlign":
        plasma(ALIGN.replace("WANTED", json.dumps(value)))
        return
    value = json.dumps(value)  # a checked value from CHOICES
    if key.startswith("dock"):
        field = {"dockHiding": "hiding", "dockHeight": "height", "dockFloating": "floating"}[key]
        plasma(f'panels().forEach(function (p) {{ if (p.location == "bottom") p.{field} = {value}; }});')
    else:
        plasma(f'panels().forEach(function (p) {{ if (p.location == "top") p.floating = {value}; }});')


# ---------------------------------------------------------------- date and time (the KalOS Clock widget)

CLOCK_KEYS = {  # setting: (widget config name, default)
    "clock24": ("use24hFormat", 1), "seconds": ("showSeconds", False), "showDate": ("showDate", True),
    "dateFirst": ("dateFirst", True), "dateFormat": ("dateFormat", "dddd d MMMM"),
    "textSize": ("textSize", 11), "weekNumbers": ("weekNumbers", False),
}


def read_clock():
    names = json.dumps({key: name for key, (name, _) in CLOCK_KEYS.items()})
    try:
        stored = json.loads(plasma(
            f'var names = {names}, out = {{}}; panels().forEach(function (p) {{'
            'p.widgets("org.kalos.clock").forEach(function (c) { c.currentConfigGroup = ["General"];'
            'for (var k in names) out[k] = String(c.readConfig(names[k], "")); }); }); print(JSON.stringify(out));'))
    except ValueError:
        stored = {}
    result = {"present": bool(stored), "zone": run("timedatectl", "show", "-p", "Timezone", "--value") or "Unknown"}
    for key, (_, default) in CLOCK_KEYS.items():
        text = stored.get(key, "")
        if text == "":
            result[key] = default
        elif isinstance(default, bool):
            result[key] = text == "true"
        elif isinstance(default, int):
            result[key] = number(text, default)
        else:
            result[key] = text
    return result


def set_clock(key, value):
    name = CLOCK_KEYS[key][0]
    plasma('panels().forEach(function (p) { p.widgets("org.kalos.clock").forEach(function (c) {'
           f'c.currentConfigGroup = ["General"]; c.writeConfig("{name}", {json.dumps(value)}); c.reloadConfig(); }}); }});')


# ---------------------------------------------------------------- display

def outputs():
    try:
        return [o for o in json.loads(run("kscreen-doctor", "-j"))["outputs"] if o.get("enabled")]
    except (ValueError, KeyError):
        return []


def read_display():
    screens = []
    for output in outputs():
        modes = {}
        for mode in output["modes"]:
            size = (mode["size"]["width"], mode["size"]["height"])
            if size[0] >= 1024 and (size not in modes or mode["refreshRate"] > modes[size]["refreshRate"]
                                    or mode["id"] == output["currentModeId"]):
                modes[size] = mode
        screens.append({
            "name": output["name"],
            "mode": output["currentModeId"],
            "scale": output["scale"],
            "modes": [{"id": m["id"], "label": f"{w} × {h}"} for (w, h), m in sorted(modes.items(), reverse=True)],
        })
    return {"screens": screens, "brightness": ctl.brightness()}


ROTATIONS = {1: "none", 2: "left", 4: "inverted", 8: "right"}  # as kscreen numbers them


def screen_command(key, name, value):
    """The kscreen-doctor argument that applies a change, and the one that undoes it."""
    for output in outputs():
        if output["name"] != name:
            continue
        if key == "mode" and value in {m["id"] for m in output["modes"]}:
            return f"output.{name}.mode.{value}", f"output.{name}.mode.{output['currentModeId']}"
        if key == "rotate" and value in ROTATIONS.values():
            before = ROTATIONS.get(output.get("rotation"), "none")
            return f"output.{name}.rotation.{value}", f"output.{name}.rotation.{before}"
        if key == "scale" and value in (1, 1.25, 1.5, 1.75, 2):
            return f"output.{name}.scale.{value}", f"output.{name}.scale.{output['scale']}"
    return None, None


# ---------------------------------------------------------------- sound

def sinks():
    try:
        return [{"name": s["name"], "label": s["description"]}
                for s in json.loads(run("pactl", "-f", "json", "list", "sinks"))]
    except (ValueError, KeyError):
        return []


def read_sound():
    volume, muted = ctl.audio(ctl.SINK)
    mic, mic_muted = ctl.audio(ctl.SOURCE)
    return {"volume": volume, "muted": muted, "mic": mic, "micMuted": mic_muted,
            "outputs": sinks(), "output": run("pactl", "get-default-sink")}


# ---------------------------------------------------------------- network

def read_network():
    devices = []
    for line in run("nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device").splitlines():
        name, kind, state = (line.split(":") + ["", ""])[:3]
        if kind not in ("ethernet", "wifi"):
            continue
        details = run("nmcli", "-g", "GENERAL.CONNECTION,IP4.ADDRESS", "device", "show", name).splitlines()
        details += ["", ""]
        devices.append({"name": name, "kind": "Wired" if kind == "ethernet" else "Wi-Fi",
                        "connected": state.startswith("connected"), "connection": details[0],
                        "address": details[1].split("/")[0]})
    return {"devices": devices, "wifi": ctl.wifi(), "bluetooth": ctl.bluetooth()}


# ---------------------------------------------------------------- power, keyboard, about

def number(text, default):
    try:
        return int(float(text))
    except ValueError:
        return default


def read_power():
    off = kread("powerdevilrc", ["AC", "Display"], "TurnOffDisplayWhenIdle", "true") == "true"
    seconds = number(kread("powerdevilrc", ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", 600), 600)
    locks = kread("kscreenlockerrc", ["Daemon"], "Autolock", "true") == "true"
    return {
        "screenOff": seconds // 60 if off else 0,
        "lockAfter": number(kread("kscreenlockerrc", ["Daemon"], "Timeout", 5), 5) if locks else 0,
        "lockOnWake": kread("kscreenlockerrc", ["Daemon"], "LockOnResume", "true") == "true",
    }


def set_power(key, value):
    if key == "screenOff":
        kwrite("powerdevilrc", ["AC", "Display"], "TurnOffDisplayWhenIdle", value > 0)
        if value:
            kwrite("powerdevilrc", ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", value * 60)
        run("busctl", "--user", "call", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
            "org.kde.Solid.PowerManagement", "reparseConfiguration")
        return
    if key == "lockAfter":
        kwrite("kscreenlockerrc", ["Daemon"], "Autolock", value > 0)
        if value:
            kwrite("kscreenlockerrc", ["Daemon"], "Timeout", value)
    else:
        kwrite("kscreenlockerrc", ["Daemon"], "LockOnResume", value)
    run("busctl", "--user", "call", "org.freedesktop.ScreenSaver", "/ScreenSaver",
        "org.kde.screensaver", "configure")


def read_keyboard():
    current = kread("kxkbrc", ["Layout"], "LayoutList", "us").split(",")[0] or "us"
    return {"layout": current, "layouts": [{"id": i, "label": n} for i, n in LAYOUTS.items()]}


def read_about():
    memory = ""
    processor = platform.machine()
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                memory = f"{int(line.split()[1]) / 1024 ** 2:.1f} GB"
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                processor = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    disk = shutil.disk_usage("/")
    return {
        "software": versions(),
        "hardware": [
            {"name": "Computer name", "value": platform.node()},
            {"name": "Processor", "value": f"{processor} ({os.cpu_count()} threads)"},
            {"name": "Memory", "value": memory or "Unknown"},
            {"name": "Storage", "value": f"{disk.free / 1e9:.1f} GB free of {disk.total / 1e9:.1f} GB"},
        ],
    }


# ---------------------------------------------------------------- one entry point for changes

def set_value(key, value):
    """Apply one setting. Anything not recognised is ignored. May return a message to show."""
    if "." in key:
        handled = system.change(key, value)
        return handled[1] if handled else more.change(key, value)
    if key in CHOICES:
        wanted = [c for c in CHOICES[key] if c == value]
        if not wanted:
            return
        value = wanted[0]  # our own object, with the right type
    if key == "wallpaper" and value in wallpaper_files():
        run("plasma-apply-wallpaperimage", value)
    elif key == "buttons":
        left = value == "left"
        kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnLeft", "XIA" if left else "M")
        kwrite("kwinrc", ["org.kde.kdecoration2"], "ButtonsOnRight", "M" if left else "IAX")
        kwin_reload()
    elif key == "animation":
        kwrite("kdeglobals", ["KDE"], "AnimationDurationFactor", value)
    elif key == "titleGradient":
        kwrite("auroraerc", ["org.kalos.decoration"], "AnimateGradient", value)
        kwin_reload()
    elif key == "night":
        if bool(value) != bool(ctl.prop(*ctl.NIGHT, "enabled")):
            ctl.toggle("night")
    elif key == "temperature" and 2000 <= int(value) <= 6500:
        kwrite("kwinrc", ["NightColor"], "NightTemperature", int(value))
    elif key in ("dockHiding", "dockHeight", "dockFloating", "barFloating", "taskbarAlign"):
        set_panel(key, value)
    elif key in CLOCK_KEYS:
        set_clock(key, value)
    elif key in ("volume", "brightness"):
        ctl.set_level(key, int(value))
    elif key == "mic":
        run("wpctl", "set-volume", ctl.SOURCE, f"{max(0, min(100, int(value)))}%")
    elif key in ("mute", "micMute"):
        ctl.toggle("mute" if key == "mute" else "mic")
    elif key == "output" and value in {s["name"] for s in sinks()}:
        run("pactl", "set-default-sink", value)
    elif key in ("wifi", "bluetooth"):
        ctl.toggle(key)
    elif key in ("screenOff", "lockAfter", "lockOnWake"):
        set_power(key, value)
    elif key == "layout" and value in LAYOUTS:
        kwrite("kxkbrc", ["Layout"], "Use", True)
        kwrite("kxkbrc", ["Layout"], "LayoutList", value)
        kwrite("kxkbrc", ["Layout"], "VariantList", "")


READERS = {"appearance": read_appearance, "dock": read_dock, "display": read_display, "sound": read_sound,
           "network": read_network, "clock": read_clock, "power": read_power, "keyboard": read_keyboard, "about": read_about,
           "updates": dict}  # drawn from update/ui.py


def add_sections(page, sections):
    """Show these data rows under a page, after anything it already has."""
    before = READERS.get(page)

    def read():
        data = before() if before else {}
        added = sections()  # one section or a list of them
        return dict(data, sections=data.get("sections", []) + (added if isinstance(added, list) else [added]))
    READERS[page] = read


for _module in (more, system):
    for _page, _sections in _module.PAGES.items():
        add_sections(_page, _sections)
    for _page, _sections in _module.EXTRAS.items():
        add_sections(_page, _sections)
