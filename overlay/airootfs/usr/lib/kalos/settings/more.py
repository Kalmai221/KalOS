"""Settings pages described as data: sections of rows, drawn by the generic renderer in Main.qml.

A reader returns [{"title": ..., "rows": [row, ...]}]. change(key, value) applies one row and may
return a message to show. Values are checked against fixed lists or what the system itself reports,
and commands never go through a shell. Anything needing admin rights goes through polkit, so the
KalOS password window asks first.
"""
import json
import os
import pwd
import re
import subprocess
from configparser import ConfigParser
from pathlib import Path

HOME = Path.home()
AUTOSTART = HOME / ".config" / "autostart"
APP_DIRS = (HOME / ".local/share/applications", Path("/usr/share/applications"),
            HOME / ".local/share/flatpak/exports/share/applications", Path("/var/lib/flatpak/exports/share/applications"))


# ---------------------------------------------------------------- helpers

def run(*command, text=None, timeout=20):
    """Output of a command, or "" if it failed."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, input=text, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def attempt(*command, text=None, ok="Saved.", failed="That did not work."):
    """Run a change that may be refused (admin prompt cancelled, for example)."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, input=text, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return failed
    if done.returncode == 0:
        return ok
    if done.returncode == 126:
        return "Cancelled."
    lines = done.stderr.strip().splitlines()
    return f"{failed} {lines[-1]}" if lines else failed


def kread(file, group, key, default=""):
    return run("kreadconfig6", "--file", file, "--group", group, "--key", key, "--default", str(default))


def kwrite(file, group, key, value):
    if isinstance(value, bool):
        value = "true" if value else "false"
    run("kwriteconfig6", "--notify", "--file", file, "--group", group, "--key", key, "--", str(value))


def kwin_reload():
    run("busctl", "--user", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure")


def section(title, *rows):
    return {"title": title, "rows": [r for r in rows if r]}


def toggle(key, title, value, about=""):
    return {"type": "toggle", "key": key, "title": title, "about": about, "value": bool(value)}


def segmented(key, title, value, options, about=""):
    return {"type": "segmented", "key": key, "title": title, "about": about, "value": value,
            "options": [{"name": n, "value": v} for n, v in options]}


def slider(key, title, value, low, high, unit="", about=""):
    return {"type": "slider", "key": key, "title": title, "about": about, "value": value,
            "min": low, "max": high, "unit": unit}


def select(key, title, value, options, about=""):
    """A drop-down, for long lists. options: [(name, value)]"""
    return {"type": "select", "key": key, "title": title, "about": about, "value": value,
            "options": [{"name": n, "value": v} for n, v in options]}


def button(key, title, label, about="", value=""):
    return {"type": "button", "key": key, "title": title, "about": about, "label": label, "value": value}


def info(title, value="", about=""):
    return {"type": "info", "title": title, "value": value, "about": about}


def form(key, title, label, fields, about=""):
    """Text boxes and a button. fields: [(id, hint, secret)]"""
    return {"type": "form", "key": key, "title": title, "about": about, "label": label,
            "fields": [{"id": i, "hint": h, "secret": s} for i, h, s in fields]}


# ---------------------------------------------------------------- mouse and touchpad

INPUT = "/org/kde/KWin/InputDevice"


def bus_json(*command):
    try:
        return json.loads(run("busctl", "--user", "--json=short", *command))["data"]
    except (ValueError, KeyError):
        return None


def pointers():
    """(path, properties) of every pointing device KWin knows."""
    names = bus_json("get-property", "org.kde.KWin", INPUT, "org.kde.KWin.InputDeviceManager", "devicesSysNames") or []
    found = []
    for name in names:
        path = f"{INPUT}/{name}"
        data = bus_json("call", "org.kde.KWin", path, "org.freedesktop.DBus.Properties", "GetAll",
                        "s", "org.kde.KWin.InputDevice")
        if data:
            properties = {k: v["data"] for k, v in data[0].items()}
            if properties.get("pointer"):
                found.append((path, properties))
    return found


def read_mouse():
    devices = pointers()
    sections = []
    for kind, title, group in (("mouse", "MOUSE", [d for d in devices if not d[1].get("touchpad")]),
                               ("pad", "TOUCHPAD", [d for d in devices if d[1].get("touchpad")])):
        if not group:
            continue
        # show the device that can do the most
        p = max(group, key=lambda d: sum(bool(d[1].get(f)) for f in
                                         ("supportsPointerAcceleration", "supportsNaturalScroll", "supportsLeftHanded")))[1]
        sections.append(section(
            title,
            p.get("supportsPointerAcceleration") and slider(
                f"{kind}.speed", "Pointer speed", round(p.get("pointerAcceleration", 0) * 100), -100, 100),
            p.get("supportsPointerAccelerationProfileAdaptive", True) and toggle(
                f"{kind}.accel", "Acceleration", p.get("pointerAccelerationProfileAdaptive"),
                "Move further when you move fast"),
            segmented(f"{kind}.scroll", "Scroll speed", p.get("scrollFactor", 1),
                      [("Slow", 0.5), ("Normal", 1), ("Fast", 1.5), ("Fastest", 3)]),
            p.get("supportsNaturalScroll") and toggle(
                f"{kind}.natural", "Natural scrolling", p.get("naturalScroll"), "Content follows your fingers"),
            p.get("supportsLeftHanded") and toggle(f"{kind}.left", "Left-handed buttons", p.get("leftHanded")),
            kind == "pad" and toggle("pad.tap", "Tap to click", p.get("tapToClick")),
            kind == "pad" and toggle("pad.typing", "Off while typing", p.get("disableWhileTyping")),
        ))
    return sections or [section("", info("No mouse or touchpad found"))]


def set_mouse(key, value):
    kind, name = key.split(".")
    changes = {"speed": ("pointerAcceleration", "d"), "accel": ("pointerAccelerationProfileAdaptive", "b"),
               "scroll": ("scrollFactor", "d"), "natural": ("naturalScroll", "b"), "left": ("leftHanded", "b"),
               "tap": ("tapToClick", "b"), "typing": ("disableWhileTyping", "b")}
    if name not in changes:
        return
    prop, kind_of = changes[name]
    if name == "speed":
        value = max(-100, min(100, float(value))) / 100
    elif name == "scroll":
        value = max(0.1, min(5, float(value)))
    for path, properties in pointers():
        if bool(properties.get("touchpad")) != (kind == "pad"):
            continue
        if name == "accel" and not value:
            run("busctl", "--user", "set-property", "org.kde.KWin", path, "org.kde.KWin.InputDevice",
                "pointerAccelerationProfileFlat", "b", "true")
            continue
        text = ("true" if value else "false") if kind_of == "b" else str(value)
        run("busctl", "--user", "set-property", "org.kde.KWin", path, "org.kde.KWin.InputDevice",
            prop, kind_of, "--", text)


# ---------------------------------------------------------------- windows and desktops

VDESK = ("org.kde.KWin", "/VirtualDesktopManager", "org.kde.KWin.VirtualDesktopManager")


def desktops():
    return bus_json("get-property", *VDESK, "desktops") or []


WINDOW_KEYS = {  # key: (kwinrc name, default, [(label, value)])
    "win.focus": ("FocusPolicy", "ClickToFocus", [("Click", "ClickToFocus"), ("Follow mouse", "FocusFollowsMouse")]),
    "win.double": ("TitlebarDoubleClickCommand", "Maximize",
                   [("Maximise", "Maximize"), ("Minimise", "Minimize"), ("Nothing", "Nothing")]),
    "win.place": ("Placement", "Centered", [("Centre", "Centered"), ("Smart", "Smart"), ("At mouse", "UnderMouse")]),
}
WINDOW_TOGGLES = {"win.maxedge": ("ElectricBorderMaximize", "Drag to the top to maximise"),
                  "win.tile": ("ElectricBorderTiling", "Drag to a side to tile")}


def read_windows():
    titles = {"win.focus": "Focus a window by", "win.double": "Double-click on a title bar",
              "win.place": "Where new windows open"}
    return [
        section("WINDOWS", *[segmented(k, titles[k], kread("kwinrc", "Windows", name, default), options)
                             for k, (name, default, options) in WINDOW_KEYS.items()]),
        section("SCREEN EDGES", *[toggle(k, title, kread("kwinrc", "Windows", name, "true") == "true")
                                  for k, (name, title) in WINDOW_TOGGLES.items()]),
        section("VIRTUAL DESKTOPS", segmented("win.desktops", "Number of desktops", len(desktops()),
                                              [(str(n), n) for n in range(1, 7)],
                                              "Switch with Ctrl+Meta and the arrow keys")),
    ]


def set_windows(key, value):
    if key in WINDOW_KEYS and value in [v for _, v in WINDOW_KEYS[key][2]]:
        kwrite("kwinrc", "Windows", WINDOW_KEYS[key][0], value)
        kwin_reload()
    elif key in WINDOW_TOGGLES:
        kwrite("kwinrc", "Windows", WINDOW_TOGGLES[key][0], bool(value))
        kwin_reload()
    elif key == "win.desktops" and value in range(1, 7):
        current = desktops()
        for position in range(len(current), value):
            run("busctl", "--user", "call", *VDESK, "createDesktop", "us", str(position), f"Desktop {position + 1}")
        for desktop in current[value:]:
            run("busctl", "--user", "call", *VDESK, "removeDesktop", "s", desktop[1])


# ---------------------------------------------------------------- icons, pointer and text

ICONS = Path("/usr/share/icons")
FONTS = (("General", "font"), ("General", "menuFont"), ("General", "toolBarFont"), ("WM", "activeFont"))


def themes(cursor):
    found = []
    for folder in sorted(ICONS.iterdir()) if ICONS.is_dir() else []:
        if cursor:
            if (folder / "cursors").is_dir() and folder.name != "default":
                found.append(folder.name)
        elif (folder / "index.theme").is_file() and folder.name not in ("default", "hicolor", "locolor") \
                and any((folder / s).exists() for s in ("apps", "48x48", "64x64", "scalable", "places")):
            found.append(folder.name)
    return found


def text_size():
    parts = kread("kdeglobals", "General", "font", "Inter,10").split(",")
    return int(float(parts[1])) if len(parts) > 1 else 10


def read_themes():
    icon = kread("kdeglobals", "Icons", "Theme", "Papirus-Dark")
    cursor = kread("kcminputrc", "Mouse", "cursorTheme", "breeze_cursors")
    size = kread("kcminputrc", "Mouse", "cursorSize", 24)
    return [
        section("ICONS", select("theme.icons", "Icon theme", icon, [(t, t) for t in themes(False)])),
        section("POINTER",
                select("theme.cursor", "Pointer theme", cursor, [(t.replace("_", " "), t) for t in themes(True)]),
                segmented("theme.cursorSize", "Pointer size", int(size) if size.isdigit() else 24,
                          [("Normal", 24), ("Large", 36), ("Huge", 48)], "Apps opened afterwards use the new size")),
        section("TEXT", segmented("theme.text", "Text size in apps", text_size(),
                                  [("Small", 9), ("Normal", 10), ("Large", 11), ("Larger", 13)],
                                  "Apps opened afterwards use the new size")),
    ]


def set_themes(key, value):
    if key == "theme.icons" and value in themes(False):
        run("/usr/lib/plasma-changeicons", value)
    elif key == "theme.cursor" and value in themes(True):
        run("plasma-apply-cursortheme", value)
    elif key == "theme.cursorSize" and value in (24, 36, 48):
        kwrite("kcminputrc", "Mouse", "cursorSize", value)
        run("plasma-apply-cursortheme", kread("kcminputrc", "Mouse", "cursorTheme", "breeze_cursors"))
    elif key == "theme.text" and value in (9, 10, 11, 13):
        for group, name in FONTS:
            parts = kread("kdeglobals", group, name, "Inter,10,-1,5,50,0,0,0,0,0").split(",")
            if len(parts) > 1:
                parts[1] = str(value)
                kwrite("kdeglobals", group, name, ",".join(parts))


# ---------------------------------------------------------------- notifications

def read_notifications():
    until = kread("plasmanotifyrc", "DoNotDisturb", "Until")
    quiet = bool(until) and int(until.split(",")[0]) > 2000 and tuple(map(int, until.split(",")[:3])) > today()
    return [section("NOTIFICATIONS",
                    toggle("note.quiet", "Do not disturb", quiet, "No popups; they still collect under the bell"),
                    button("note.test", "Test notification", "Send"))]


def today():
    import datetime
    now = datetime.date.today()
    return now.year, now.month, now.day


def set_notifications(key, value):
    if key == "note.quiet":
        if value:
            kwrite("plasmanotifyrc", "DoNotDisturb", "Until", f"{today()[0] + 1},1,1,0,0,0")
        else:
            run("kwriteconfig6", "--notify", "--file", "plasmanotifyrc", "--group", "DoNotDisturb",
                "--key", "Until", "--delete")
    elif key == "note.test":
        run("notify-send", "-a", "KalOS Settings", "Test notification", "This is what a notification looks like.")


# ---------------------------------------------------------------- default and startup apps

KINDS = {"browser": ("Web browser", ["x-scheme-handler/https", "x-scheme-handler/http", "text/html"]),
         "editor": ("Text editor", ["text/plain"]),
         "files": ("File manager", ["inode/directory"]),
         "images": ("Pictures", ["image/png", "image/jpeg", "image/webp", "image/gif"]),
         "video": ("Video", ["video/mp4", "video/x-matroska", "video/webm"]),
         "music": ("Music", ["audio/mpeg", "audio/flac", "audio/ogg"]),
         "pdf": ("PDF documents", ["application/pdf"])}


def desktop_entry(path):
    parser = ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding="utf-8")
        return dict(parser["Desktop Entry"])
    except Exception:  # a broken launcher is simply not offered
        return {}


def applications():
    """{desktop id: entry} of the apps a menu would show."""
    found = {}
    for folder in APP_DIRS:
        for path in sorted(folder.glob("*.desktop")) if folder.is_dir() else []:
            if path.name not in found:
                entry = desktop_entry(path)
                if entry.get("Type") == "Application" and entry.get("NoDisplay") != "true" and entry.get("Name"):
                    found[path.name] = dict(entry, _path=str(path))
    return found


def handlers(apps, mime):
    return sorted(((e["Name"], i) for i, e in apps.items() if mime in e.get("MimeType", "").split(";")),
                  key=lambda pair: pair[0].lower())


def startup_entries():
    return {p.name: desktop_entry(p) for p in sorted(AUTOSTART.glob("*.desktop"))} if AUTOSTART.is_dir() else {}


def read_apps():
    apps = applications()
    defaults = []
    for kind, (title, mimes) in KINDS.items():
        options = handlers(apps, mimes[0])
        if options:
            defaults.append(select(f"apps.default.{kind}", title,
                                   run("xdg-mime", "query", "default", mimes[0]), options))
    startup = []
    for name, entry in startup_entries().items():
        startup.append(toggle(f"apps.start.{name}", entry.get("Name", name), entry.get("Hidden") != "true"))
    startup.append(select("apps.add", "Add an app", "", [("Choose…", "")] + sorted(
        ((e["Name"], i) for i, e in apps.items() if i not in startup_entries()), key=lambda p: p[0].lower())))
    return [section("DEFAULT APPS", *defaults), section("OPEN WHEN YOU SIGN IN", *startup)]


def set_apps(key, value):
    apps = applications()
    if key.startswith("apps.default."):
        mimes = KINDS.get(key.rsplit(".", 1)[1], ("", []))[1]
        if mimes and value in apps:
            run("xdg-mime", "default", value, *mimes)
    elif key.startswith("apps.start."):
        name = key[len("apps.start."):]
        if name in startup_entries():
            run("kwriteconfig6", "--file", str(AUTOSTART / name), "--group", "Desktop Entry",
                "--key", "Hidden", "--", "false" if value else "true")
    elif key == "apps.add" and value in apps:
        AUTOSTART.mkdir(parents=True, exist_ok=True)
        (AUTOSTART / value).write_bytes(Path(apps[value]["_path"]).read_bytes())


# ---------------------------------------------------------------- accessibility

ACCESS = {"access.sticky": ("kaccessrc", "Keyboard", "StickyKeys", "Sticky keys",
                            "Press Ctrl, Shift and Alt one at a time"),
          "access.slow": ("kaccessrc", "Keyboard", "SlowKeys", "Slow keys", "A key must be held before it counts"),
          "access.bounce": ("kaccessrc", "Keyboard", "BounceKeys", "Bounce keys", "Ignore quick repeated presses")}
EFFECTS = {"access.zoom": ("zoom", "Screen zoom", "Meta and + or - to zoom", True),
           "access.invert": ("invert", "Invert colours", "Meta+Ctrl+I once switched on", False),
           "access.shake": ("shakecursor", "Shake to find the pointer", "", True)}


def read_accessibility():
    return [
        section("KEYBOARD", *[toggle(k, t, kread(f, g, n, "false") == "true", a)
                              for k, (f, g, n, t, a) in ACCESS.items()]),
        section("SEEING", *[toggle(k, t, kread("kwinrc", "Plugins", f"{e}Enabled", str(d).lower()) == "true", a)
                            for k, (e, t, a, d) in EFFECTS.items()]),
    ]


def set_accessibility(key, value):
    if key in ACCESS:
        kwrite(*ACCESS[key][:3], bool(value))
        kwin_reload()
    elif key in EFFECTS:
        effect = EFFECTS[key][0]
        kwrite("kwinrc", "Plugins", f"{effect}Enabled", bool(value))
        run("busctl", "--user", "call", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects",
            "loadEffect" if value else "unloadEffect", "s", effect)


# ---------------------------------------------------------------- accounts

def accounts():
    return [u for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000]


def full_name(user):
    return user.pw_gecos.split(",")[0] or user.pw_name


def read_users():
    me = os.getuid()
    sections = []
    for user in sorted(accounts(), key=lambda u: u.pw_uid != me):
        name = user.pw_name
        sections.append(section(
            ("YOUR ACCOUNT" if user.pw_uid == me else "ACCOUNT") + f"  ·  {name}",
            info(full_name(user), "This is you" if user.pw_uid == me else ""),
            form(f"users.name.{name}", "Change the shown name", "Save", [("name", "Full name", False)]),
            form(f"users.password.{name}", "Set a new password", "Set",
                 [("one", "New password", True), ("two", "Repeat it", True)]),
            button(f"users.nopassword.{name}", "Remove the password", "Remove",
                   "Anyone at this computer can then sign in to this account"),
        ))
    sections.append(section("NEW ACCOUNT", form(
        "users.add", "Add an account", "Add", [("user", "User name", False), ("name", "Full name", False)],
        "Set its password afterwards; until then it cannot sign in")))
    return sections


def set_users(key, value):
    names = [u.pw_name for u in accounts()]
    parts = key.split(".", 2)
    action = parts[1]
    values = value if isinstance(value, dict) else {}
    full = str(values.get("name", "")).strip()
    if any(c in full for c in ":,\n\r") or len(full) > 80:
        return "A name cannot contain : or , or line breaks."
    if action == "add":
        user = str(values.get("user", "")).strip()
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user):
            return "User names are lower-case letters, digits, - and _."
        if user in [u.pw_name for u in pwd.getpwall()]:
            return "That user name is taken."
        return attempt("pkexec", "/usr/bin/useradd", "-m", "-c", full or user, "--", user,
                       ok=f"Added {user}. Now set a password for it.")
    user = parts[2] if len(parts) > 2 else ""
    if user not in names:
        return
    if action == "name":
        if not full:
            return "Type a name first."
        return attempt("pkexec", "/usr/bin/usermod", "-c", full, "--", user, ok="Name changed.")
    if action == "password":
        one, two = str(values.get("one", "")), str(values.get("two", ""))
        if not one:
            return "Type a password first."
        if one != two:
            return "The two passwords are not the same."
        if "\n" in one or "\r" in one:
            return "A password cannot contain line breaks."
        # on standard input, so it never appears in the list of running programs
        return attempt("pkexec", "/usr/bin/chpasswd", text=f"{user}:{one}\n", ok="Password changed.")
    if action == "nopassword":
        return attempt("pkexec", "/usr/bin/passwd", "-d", "--", user, ok="Password removed.")


# ---------------------------------------------------------------- extra sections for existing pages

def wifi_networks():
    names = []
    for line in run("nmcli", "-t", "-f", "SSID", "device", "wifi", "list").splitlines():
        name = line.replace("\\:", ":").replace("\\\\", "\\")
        if name and name not in names:
            names.append(name)
    return names


def read_wifi():
    names = wifi_networks()
    if not names:
        return []
    return [section("JOIN A NETWORK",
                    select("net.pick", "Network", kread("kalossettingsrc", "Network", "Chosen"),
                           [("Choose…", "")] + [(n, n) for n in sorted(names, key=str.lower)]),
                    form("net.join", "Password", "Connect", [("password", "Leave empty for an open network", True)]))]


def set_wifi(key, value):
    if key == "net.pick" and value in wifi_networks():
        kwrite("kalossettingsrc", "Network", "Chosen", value)
    elif key == "net.join":
        name = kread("kalossettingsrc", "Network", "Chosen")
        if name not in wifi_networks():
            return "Choose a network first."
        password = str((value or {}).get("password", ""))
        command = ["nmcli", "--ask", "device", "wifi", "connect", name] if password else \
                  ["nmcli", "device", "wifi", "connect", name]
        return attempt(*command, text=password + "\n" if password else None,
                       ok=f"Connected to {name}.", failed="Could not connect.")


def time_zones():
    return run("timedatectl", "list-timezones").splitlines()


def read_time():
    return [section("TIME ZONE",
                    select("time.zone", "Time zone", run("timedatectl", "show", "-p", "Timezone", "--value"),
                           [(z.replace("_", " "), z) for z in time_zones()], "Asks for permission to change"),
                    toggle("time.auto", "Set the time automatically",
                           run("timedatectl", "show", "-p", "NTP", "--value") == "yes", "From internet time servers"))]


def set_time(key, value):
    if key == "time.zone" and value in time_zones():
        return attempt("timedatectl", "set-timezone", value, ok="Time zone changed.")
    if key == "time.auto":
        return attempt("timedatectl", "set-ntp", "true" if value else "false", ok="Saved.")


def read_typing():
    delay = kread("kcminputrc", "Keyboard", "RepeatDelay", 600)
    rate = kread("kcminputrc", "Keyboard", "RepeatRate", 25)
    lock = kread("kcminputrc", "Keyboard", "NumLock", 2)
    return [section("TYPING",
                    segmented("type.delay", "Delay before a held key repeats", int(float(delay or 600)),
                              [("Short", 250), ("Medium", 400), ("Long", 600)]),
                    slider("type.rate", "Repeat speed", int(float(rate or 25)), 5, 60, " /s"),
                    segmented("type.numlock", "Num Lock when you sign in", int(lock or 2),
                              [("On", 0), ("Off", 1), ("Leave it", 2)]))]


def set_typing(key, value):
    if key == "type.delay" and value in (250, 400, 600):
        kwrite("kcminputrc", "Keyboard", "RepeatDelay", value)
    elif key == "type.rate":
        kwrite("kcminputrc", "Keyboard", "RepeatRate", max(5, min(60, int(value))))
    elif key == "type.numlock" and value in (0, 1, 2):
        kwrite("kcminputrc", "Keyboard", "NumLock", value)


# ---------------------------------------------------------------- one entry point

PAGES = {"mouse": read_mouse, "windows": read_windows, "themes": read_themes,
         "notifications": read_notifications, "apps": read_apps, "accessibility": read_accessibility,
         "users": read_users}
EXTRAS = {"network": read_wifi, "clock": read_time, "keyboard": read_typing}  # added under existing pages
SETTERS = {"mouse": set_mouse, "pad": set_mouse, "win": set_windows, "theme": set_themes,
           "note": set_notifications, "apps": set_apps, "access": set_accessibility, "users": set_users,
           "net": set_wifi, "time": set_time, "type": set_typing}


def change(key, value):
    setter = SETTERS.get(key.split(".", 1)[0])
    return setter(key, value) if setter and "." in key else None
