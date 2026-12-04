"""The rest of what a desktop can be set to, so KDE System Settings is not needed.

Plain on/off and pick-one options are a table (OPTIONS); anything that needs to look at the system
has its own reader and setter. Same rules as more.py: no shell, values checked against fixed lists
or what the system reports, admin changes go through polkit.
"""
import os
import re
import shutil
from configparser import ConfigParser
from pathlib import Path

from more import (HOME, attempt, bus_json, button, form, info, kread, kwin_reload, kwrite, run, section,
                  segmented, select, slider, toggle)

ADMIN = ["pkexec", "/usr/bin/python", "/usr/lib/kalos/settings/admin.py"]
SHARE = (HOME / ".local/share", Path("/usr/local/share"), Path("/usr/share"))


def have(program):
    return shutil.which(program) is not None


def chosen(name, allowed, fallback=""):
    """The item last picked in a drop-down (the page then shows that item's options)."""
    value = kread("kalossettingsrc", "Chosen", name, fallback)
    return value if value in allowed else fallback


def choose(name, value, allowed):
    if value in allowed:
        kwrite("kalossettingsrc", "Chosen", name, value)


def ini(path):
    parser = ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding="utf-8")
    except Exception:  # an unreadable file reads as empty
        return ConfigParser()
    return parser


def installed(subfolder, marker=None):
    """Names of themes and the like found under the data folders."""
    names = set()
    for base in SHARE:
        folder = base / subfolder
        if folder.is_dir():
            names.update(p.name for p in folder.iterdir() if p.is_dir() and (marker is None or (p / marker).exists()))
    return sorted(names, key=str.lower)


# ---------------------------------------------------------------- the table of simple options
# key: (file, group, name, default, title, about, choices)   choices None = on/off

ON_OFF = None
EDGES = [("Nothing", "None"), ("Show desktop", "ShowDesktop"), ("Lock screen", "LockScreen"),
         ("Search", "KRunner"), ("App launcher", "ApplicationLauncher"), ("Activities", "ActivityManager")]
IDLE_ACTIONS = [("Nothing", 0), ("Sleep", 1), ("Shut down", 8), ("Lock", 32), ("Screen off", 64)]
BUTTON_ACTIONS = [("Nothing", 0), ("Sleep", 1), ("Hibernate", 2), ("Shut down", 8), ("Ask", 16), ("Lock", 32)]

OPTIONS = {
    "ws.single": ("kdeglobals", "KDE", "SingleClick", "false", "Open files with one click", "", ON_OFF),
    "ws.tooltips": ("plasmarc", "PlasmaToolTips", "Delay", "700", "Pop-up hints", "", [("Quick", "200"), ("Normal", "700"), ("Off", "-1")]),
    "ws.scrollbar": ("kdeglobals", "KDE", "ScrollbarLeftClickNavigatesByPage", "false", "Click in a scroll bar", "",
                     [("Jump to there", "false"), ("One page", "true")]),
    "ws.paste": ("kwinrc", "Wayland", "EnablePrimarySelection", "true", "Paste with the middle button", "Takes effect at next sign-in", ON_OFF),
    "ses.confirm": ("ksmserverrc", "General", "confirmLogout", "true", "Ask before signing out", "", ON_OFF),
    "ses.restore": ("ksmserverrc", "General", "loginMode", "restorePreviousLogout", "When you sign in", "",
                    [("Reopen apps", "restorePreviousLogout"), ("Start empty", "emptySession")]),
    "edge.TopLeft": ("kwinrc", "ElectricBorders", "TopLeft", "None", "Top left corner", "", EDGES),
    "edge.TopRight": ("kwinrc", "ElectricBorders", "TopRight", "None", "Top right corner", "", EDGES),
    "edge.BottomLeft": ("kwinrc", "ElectricBorders", "BottomLeft", "None", "Bottom left corner", "", EDGES),
    "edge.BottomRight": ("kwinrc", "ElectricBorders", "BottomRight", "None", "Bottom right corner", "", EDGES),
    "tab.layout": ("kwinrc", "TabBox", "LayoutName", "org.kde.breeze.desktop", "Alt+Tab shows", "",
                   [("Thumbnails", "org.kde.breeze.desktop"), ("Compact list", "compact"), ("Large icons", "big_icons"),
                    ("Cover flow", "coverswitch"), ("Grid", "thumbnail_grid")]),
    "tab.minimised": ("kwinrc", "TabBox", "MinimizedMode", "0", "Alt+Tab includes minimised windows", "", [("Yes", "0"), ("No", "1")]),
    "tab.desktop": ("kwinrc", "TabBox", "DesktopMode", "1", "Alt+Tab covers", "", [("This desktop", "1"), ("All desktops", "0")]),
    "wina.raise": ("kwinrc", "Windows", "ClickRaise", "true", "Click raises a window", "", ON_OFF),
    "wina.snap": ("kwinrc", "Windows", "WindowSnapZone", "10", "Windows snap to each other", "",
                  [("Off", "0"), ("Near", "10"), ("Far", "24")]),
    "wina.dialogs": ("kwinrc", "Plugins", "dialogparentEnabled", "true", "Dim the window behind a dialog", "", ON_OFF),
    "xw.keys": ("kwinrc", "Xwayland", "XwaylandEavesdrops", "Combinations", "Older apps may see key presses",
                "For global shortcuts in X11 apps; “All” lets them read everything you type",
                [("Never", "None"), ("Shortcuts", "Combinations"), ("All", "All")]),
    "night.mode": ("kwinrc", "NightColor", "Mode", "DarkLight", "Night light schedule", "",
                   [("Evenings", "DarkLight"), ("Always on", "Constant")]),
    "spell.auto": ("KDE/Sonnet.conf", "General", "checkerEnabledByDefault", "false", "Check spelling as you type", "", ON_OFF),
    "spell.skipcaps": ("KDE/Sonnet.conf", "General", "checkUppercase", "true", "Check words in capitals", "", ON_OFF),
    "spell.lang": ("KDE/Sonnet.conf", "General", "defaultLanguage", "en_US", "Dictionary", "",
                   [("English (US)", "en_US"), ("English (UK)", "en_GB"), ("German", "de_DE"), ("French", "fr_FR"), ("Spanish", "es_ES")]),
    "search.index": ("baloofilerc", "Basic Settings", "Indexing-Enabled", "true", "Index files for search", "", ON_OFF),
    "search.content": ("baloofilerc", "General", "only basic indexing", "false", "Search inside files", "",
                       [("Names and contents", "false"), ("Names only", "true")]),
    "search.free": ("krunnerrc", "General", "FreeFloating", "false", "Search box appears", "", [("At the top", "false"), ("In the middle", "true")]),
    "search.history": ("krunnerrc", "General", "historyBehavior", "ImmediateCompletion", "Remember searches", "",
                       [("Yes", "ImmediateCompletion"), ("No", "Disabled")]),
    "recent.keep": ("kactivitymanagerd-pluginsrc", "Plugin-org.kde.ActivityManager.Resources.Scoring", "what-to-remember", "0",
                    "Remember opened files", "", [("All apps", "0"), ("Never", "2")]),
    "recent.months": ("kactivitymanagerd-pluginsrc", "Plugin-org.kde.ActivityManager.Resources.Scoring", "keep-history-for", "0",
                      "Keep history for", "", [("Forever", "0"), ("1 month", "1"), ("3 months", "3"), ("A year", "12")]),
    "web.on": ("kuriikwsfilterrc", "General", "EnableWebShortcuts", "true", "Web search keywords", "Type “gg: words” in search", ON_OFF),
    "web.default": ("kuriikwsfilterrc", "General", "DefaultWebShortcut", "duckduckgo", "Default web search", "",
                    [("DuckDuckGo", "duckduckgo"), ("Google", "google"), ("Wikipedia", "wikipedia"), ("Bing", "bing")]),
    "fb.level": ("PlasmaUserFeedback", "Global", "FeedbackLevel", "0", "Send usage data to KDE", "Nothing is sent when off",
                 [("Off", "0"), ("Basic", "16"), ("Detailed", "64")]),
    "mount.on": ("kded_device_automounterrc", "General", "AutomountEnabled", "false", "Open drives automatically", "", ON_OFF),
    "mount.login": ("kded_device_automounterrc", "General", "AutomountOnLogin", "false", "…when you sign in", "", ON_OFF),
    "mount.plug": ("kded_device_automounterrc", "General", "AutomountOnPlugin", "false", "…when you plug them in", "", ON_OFF),
    "mount.new": ("kded_device_automounterrc", "General", "AutomountUnknownDevices", "false", "…even drives never seen before", "", ON_OFF),
    "font.smooth": ("kdeglobals", "General", "XftAntialias", "true", "Smooth text", "", ON_OFF),
    "font.hint": ("kdeglobals", "General", "XftHintStyle", "hintslight", "Hinting", "",
                  [("None", "hintnone"), ("Slight", "hintslight"), ("Medium", "hintmedium"), ("Full", "hintfull")]),
    "font.sub": ("kdeglobals", "General", "XftSubPixel", "rgb", "Sub-pixel order", "", [("None", "none"), ("RGB", "rgb"), ("BGR", "bgr")]),
    "gfx.backend": ("kdeglobals", "QtQuickRendererSettings", "SceneGraphBackend", "auto", "Drawing of app interfaces",
                    "“Software” helps with broken graphics drivers", [("Automatic", "auto"), ("Software", "software")]),
    "pow.idle": ("powerdevilrc", "AC/SuspendAndShutdown", "AutoSuspendAction", "0", "When left idle (plugged in)", "", [(n, str(v)) for n, v in IDLE_ACTIONS[:3]]),
    "pow.idlebat": ("powerdevilrc", "Battery/SuspendAndShutdown", "AutoSuspendAction", "1", "When left idle (battery)", "", [(n, str(v)) for n, v in IDLE_ACTIONS[:3]]),
    "pow.button": ("powerdevilrc", "AC/SuspendAndShutdown", "PowerButtonAction", "16", "Power button", "", [(n, str(v)) for n, v in BUTTON_ACTIONS]),
    "pow.lid": ("powerdevilrc", "AC/SuspendAndShutdown", "LidAction", "1", "Closing the lid", "", [(n, str(v)) for n, v in BUTTON_ACTIONS]),
    "pow.dim": ("powerdevilrc", "AC/Display", "DimDisplayWhenIdle", "true", "Dim the screen when idle", "", ON_OFF),
    "acc.mousekeys": ("kaccessrc", "Mouse", "MouseKeys", "false", "Move the pointer with the number pad", "", ON_OFF),
    "acc.bell": ("kaccessrc", "Bell", "VisibleBell", "false", "Flash the screen for alert sounds", "", ON_OFF),
    "acc.colour": ("kwinrc", "Plugins", "colorblindnesscorrectionEnabled", "false", "Colour-blindness correction", "", ON_OFF),
    "acc.colourkind": ("kwinrc", "Effect-colorblindnesscorrection", "Mode", "0", "Correct for", "",
                       [("Protanopia", "0"), ("Deuteranopia", "1"), ("Tritanopia", "2")]),
    "acc.locate": ("kwinrc", "Plugins", "mouseclickEnabled", "false", "Show where you click", "", ON_OFF),
    "acc.track": ("kwinrc", "Plugins", "trackmouseEnabled", "false", "Circle the pointer with Ctrl+Meta", "", ON_OFF),
    "note.position": ("plasmanotifyrc", "Notifications", "PopupPosition", "CloseToWidget", "Popups appear", "",
                      [("Near the bell", "CloseToWidget"), ("Top right", "TopRight"), ("Bottom right", "BottomRight")]),
    "note.low": ("plasmanotifyrc", "Notifications", "LowPriorityPopups", "true", "Popups for low priority", "", ON_OFF),
    "note.mirror": ("plasmanotifyrc", "DoNotDisturb", "WhenScreensMirrored", "true", "Quiet while screens are mirrored", "", ON_OFF),
    "vk.kind": ("kwinrc", "Wayland", "VirtualKeyboardEnabled", "true", "On-screen keyboard", "Needs a keyboard app installed", ON_OFF),
    "kbd.model": ("kxkbrc", "Layout", "Model", "pc105", "Keyboard model", "", [("105 keys", "pc105"), ("104 keys", "pc104")]),
    "kbd.caps": ("kxkbrc", "Layout", "Options", "", "Caps Lock key", "",
                 [("Caps Lock", ""), ("Escape", "caps:escape"), ("Control", "ctrl:nocaps"), ("Off", "caps:none")]),
}

KWIN_FILES = ("kwinrc", "kaccessrc", "kxkbrc")


def rows(*keys):
    made = []
    for key in keys:
        file, group, name, default, title, about, choices = OPTIONS[key]
        value = read_key(file, group, name, default)
        made.append(toggle(key, title, value == "true", about) if choices is ON_OFF
                    else segmented(key, title, value, choices, about) if len(choices) <= 4
                    else select(key, title, value, choices, about))
    return made


def group_args(group):
    """"A/B" means group B inside group A."""
    args = []
    for part in group.split("/"):
        args += ["--group", part]
    return args


def read_key(file, group, name, default):
    return run("kreadconfig6", "--file", file, *group_args(group), "--key", name, "--default", default)


def set_option(key, value):
    file, group, name, _, _, _, choices = OPTIONS[key]
    if choices is ON_OFF:
        value = "true" if value else "false"
    elif value not in [v for _, v in choices]:
        return
    run("kwriteconfig6", "--notify", "--file", file, *group_args(group), "--key", name, "--", value)
    if file in KWIN_FILES:
        kwin_reload()
    elif file == "powerdevilrc":
        run("busctl", "--user", "call", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
            "org.kde.Solid.PowerManagement", "reparseConfiguration")
    elif file == "baloofilerc" and name == "Indexing-Enabled":
        run("balooctl6", "enable" if value == "true" else "disable")


# ---------------------------------------------------------------- look: themes, colours, styles

def colour_schemes():
    return sorted({p.stem for base in SHARE for p in (base / "color-schemes").glob("*.colors")}, key=str.lower)


def current_scheme():
    """The key is left out of the config when it matches the default, so ask Plasma."""
    for line in run("plasma-apply-colorscheme", "--list-schemes").splitlines():
        found = re.match(r"\s*\*\s+(\S+)\s+\(", line)
        if found:
            return found.group(1)
    return kread("kdeglobals", "General", "ColorScheme", "BreezeDark")


def widget_styles():
    names = ["Breeze", "Fusion", "Windows"]
    return (["kvantum"] if have("kvantummanager") else []) + names


def global_themes():
    return [t for t in installed("plasma/look-and-feel")
            if any((b / "plasma/look-and-feel" / t / "contents/defaults").is_file() for b in SHARE)]


def plasma_styles():
    return ["default"] + [s for s in installed("plasma/desktoptheme") if s != "default"]


def splash_themes():
    return ["None"] + [t for t in installed("plasma/look-and-feel")
                       if any((b / "plasma/look-and-feel" / t / "contents/splash").is_dir() for b in SHARE)]


def sound_themes():
    return installed("sounds", "index.theme")


def decorations():
    drawn = [(n, f"__aurorae__svg__{n}") for n in installed("aurorae/themes")
             if any(list((base / "aurorae/themes" / n).glob("decoration.svg*")) for base in SHARE)]
    return [("KalOS", "org.kalos.decoration"), ("Breeze", "breeze")] + drawn


def theme_name(theme):
    """The name a theme gives itself, falling back to its folder name."""
    for base in SHARE:
        folder = base / "plasma/look-and-feel" / theme
        if (folder / "metadata.json").is_file():
            name = plugin_info(folder)[0]
            if name != theme:
                return name
    return pretty(theme)


def pretty(name):
    return name.removesuffix(".desktop").removeprefix("org.kde.").removeprefix("org.kalos.").replace("_", " ")


def read_look():
    library = kread("kwinrc", "org.kde.kdecoration2", "library", "org.kde.breeze")
    theme = kread("kwinrc", "org.kde.kdecoration2", "theme", "")
    decoration = theme if "aurorae" in library else "breeze"
    return [section(
        "THEMES",
        select("look.global", "Global theme", "", [("Apply a theme…", "")] + [(theme_name(t), t) for t in global_themes()],
               "Replaces colours, icons and style, including the KalOS look"),
        select("look.colours", "Colour scheme", current_scheme(), [(c, c) for c in colour_schemes()]),
        select("look.style", "Application style", kread("kdeglobals", "KDE", "widgetStyle", "Breeze"), [(s, s) for s in widget_styles()]),
        select("look.plasma", "Panel and popup style", kread("plasmarc", "Theme", "name", "default"), [(pretty(s), s) for s in plasma_styles()]),
        select("look.decoration", "Title bars", decoration, decorations()),
        select("look.splash", "Splash screen", kread("ksplashrc", "KSplash", "Theme", "org.kalos.splash"), [(theme_name(s), s) for s in splash_themes()]),
        select("look.sounds", "Sound theme", kread("kdeglobals", "Sounds", "Theme", "ocean"), [(s, s) for s in sound_themes()]),
    )]


def set_look(key, value):
    if key == "look.global" and value in global_themes():
        run("plasma-apply-lookandfeel", "-a", value)
    elif key == "look.colours" and value in colour_schemes():
        run("plasma-apply-colorscheme", value)
    elif key == "look.style" and value in widget_styles():
        kwrite("kdeglobals", "KDE", "widgetStyle", value)
    elif key == "look.plasma" and value in plasma_styles():
        run("plasma-apply-desktoptheme", value)
    elif key == "look.decoration" and value in [v for _, v in decorations()]:
        breeze = value == "breeze"
        engine = "org.kde.kwin.aurorae.v2" if value.startswith("__aurorae__svg__") else "org.kde.kwin.aurorae"
        kwrite("kwinrc", "org.kde.kdecoration2", "library", "org.kde.breeze" if breeze else engine)
        kwrite("kwinrc", "org.kde.kdecoration2", "theme", "Breeze" if breeze else value)
        kwin_reload()
    elif key == "look.splash" and value in splash_themes():
        kwrite("ksplashrc", "KSplash", "Theme", value)
        kwrite("ksplashrc", "KSplash", "Engine", "none" if value == "None" else "KSplashQML")
    elif key == "look.sounds" and value in sound_themes():
        kwrite("kdeglobals", "Sounds", "Theme", value)


# ---------------------------------------------------------------- fonts

FONT_ROLES = {"general": ("General", "font", "General text"), "fixed": ("General", "fixed", "Fixed width"),
              "small": ("General", "smallestReadableFont", "Small text"), "toolbar": ("General", "toolBarFont", "Toolbars"),
              "menu": ("General", "menuFont", "Menus"), "title": ("WM", "activeFont", "Window titles")}


def families():
    return sorted({line.split(",")[0].strip() for line in run("fc-list", ":", "family").splitlines() if line.strip()}, key=str.lower)


def font_parts(role):
    group, name, _ = FONT_ROLES[role]
    return kread("kdeglobals", group, name, "Inter,10,-1,5,50,0,0,0,0,0").split(",")


def read_fonts():
    names = families()
    role = chosen("font", list(FONT_ROLES), "general")
    parts = font_parts(role)
    size = int(float(parts[1])) if len(parts) > 1 else 10
    return [
        section("FONTS",
                select("fonts.role", "Used for", role, [(t, r) for r, (_, _, t) in FONT_ROLES.items()]),
                select("fonts.family", "Font", parts[0], [(f, f) for f in names]),
                slider("fonts.size", "Size", size, 6, 24, " pt")),
        section("SMOOTHING", *rows("font.smooth", "font.hint", "font.sub")),
        section("INSTALL", form("fonts.install", "Add a font file", "Install", [("path", "Full path to a .ttf or .otf file", False)]),
                info("Installed families", str(len(names)))),
    ]


def set_fonts(key, value):
    role = chosen("font", list(FONT_ROLES), "general")
    group, name, _ = FONT_ROLES[role]
    parts = font_parts(role)
    if key == "fonts.role":
        choose("font", value, list(FONT_ROLES))
    elif key == "fonts.family" and value in families():
        parts[0] = value
        kwrite("kdeglobals", group, name, ",".join(parts))
    elif key == "fonts.size" and len(parts) > 1:
        parts[1] = str(max(6, min(24, int(value))))
        kwrite("kdeglobals", group, name, ",".join(parts))
    elif key == "fonts.install":
        path = Path(str((value or {}).get("path", "")).strip()).expanduser()
        if path.suffix.lower() not in (".ttf", ".otf", ".ttc") or not path.is_file():
            return "That is not a font file."
        target = HOME / ".local/share/fonts"
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, target / path.name)
        run("fc-cache", "-f", str(target), timeout=120)
        return "Font installed."


# ---------------------------------------------------------------- wallpaper and lock screen picture

def read_pictures():
    return [section("PICTURES",
                    form("pic.desktop", "Wallpaper from a file", "Use", [("path", "Full path to a picture", False)]),
                    form("pic.lock", "Lock screen picture", "Use", [("path", "Full path to a picture", False)]))]


def set_pictures(key, value):
    path = Path(str((value or {}).get("path", "")).strip()).expanduser()
    if path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".svg") or not path.is_file():
        return "That is not a picture file."
    if key == "pic.desktop":
        run("plasma-apply-wallpaperimage", str(path))
    else:
        for name in ("Image", "PreviewImage"):
            run("kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Greeter", "--group", "Wallpaper",
                "--group", "org.kde.image", "--group", "General", "--key", name, "--", path.resolve().as_uri())
    return "Picture set."


# ---------------------------------------------------------------- effects, scripts, services

def plugin_info(folder):
    import json
    try:
        data = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))["KPlugin"]
    except (OSError, ValueError, KeyError):
        return folder.name, False
    return data.get("Name", folder.name), bool(data.get("EnabledByDefault"))


BUILTIN_EFFECTS = {"blur": ("Blur behind panels", True), "contrast": ("Background contrast", True),
                   "wobblywindows": ("Wobbly windows", False), "magiclamp": ("Magic lamp minimise", False),
                   "overview": ("Overview", True), "slide": ("Slide between desktops", True),
                   "highlightwindow": ("Highlight window", True), "translucency": ("See-through while moving", False),
                   "magnifier": ("Magnifying glass", False), "showfps": ("Show frame rate", False)}


def plugins(kind):
    """{id: (name, on by default)} of window manager effects or scripts."""
    found = {k: v for k, v in BUILTIN_EFFECTS.items()} if kind == "effects" else {}
    for base in SHARE:
        for folder in sorted((base / "kwin" / kind).glob("*")) if (base / "kwin" / kind).is_dir() else []:
            found.setdefault(folder.name, plugin_info(folder))
    return found


def read_plugins(kind, title):
    found = plugins(kind)
    names = [name for name, _ in found.values()]
    made = [toggle(f"plug.{kind}.{i}", name if names.count(name) == 1 else f"{name} ({i})",
                   kread("kwinrc", "Plugins", f"{i}Enabled", str(default).lower()) == "true")
            for i, (name, default) in sorted(found.items(), key=lambda p: p[1][0].lower())]
    return section(title, *made) if made else section(title, info("None installed"))


def read_effects():
    return [read_plugins("effects", "EFFECTS"), read_plugins("scripts", "SCRIPTS")]


def set_plugin(key, value):
    _, kind, name = key.split(".", 2)
    if kind in ("effects", "scripts") and name in plugins(kind):
        kwrite("kwinrc", "Plugins", f"{name}Enabled", bool(value))
        kwin_reload()
        if kind == "effects":
            run("busctl", "--user", "call", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects",
                "loadEffect" if value else "unloadEffect", "s", name)


def services():
    data = bus_json("call", "org.kde.kded6", "/kded", "org.kde.kded6", "loadedModules")
    loaded = set(data[0]) if data else set()
    known = ini(HOME / ".config/kded6rc")
    named = {s.removeprefix("Module-") for s in known.sections() if s.startswith("Module-")}
    return {name: name in loaded for name in sorted(loaded | named)}


def read_services():
    made = [toggle(f"svc.{n}", n, on) for n, on in services().items()]
    return [section("BACKGROUND SERVICES", *(made or [info("None reported")]))]


def set_service(key, value):
    name = key.split(".", 1)[1]
    if name in services():
        kwrite("kded6rc", f"Module-{name}", "autoload", bool(value))
        run("busctl", "--user", "call", "org.kde.kded6", "/kded", "org.kde.kded6",
            "loadModule" if value else "unloadModule", "s", name)


# ---------------------------------------------------------------- activities

ACTIVITIES = ("org.kde.ActivityManager", "/ActivityManager/Activities", "org.kde.ActivityManager.Activities")


def activities():
    data = bus_json("call", *ACTIVITIES, "ListActivities")
    found = {}
    for uid in data[0] if data else []:
        name = bus_json("call", *ACTIVITIES, "ActivityName", "s", uid)
        found[uid] = name[0] if name else uid
    return found


def read_activities():
    current = bus_json("call", *ACTIVITIES, "CurrentActivity")
    found = activities()
    return section("ACTIVITIES",
                   select("activity.current", "Current activity", current[0] if current else "", [(n, i) for i, n in found.items()]),
                   form("activity.add", "New activity", "Add", [("name", "Name", False)]),
                   len(found) > 1 and button("activity.remove", "Remove the current activity", "Remove"))


def set_activity(key, value):
    found = activities()
    if key == "activity.current" and value in found:
        run("busctl", "--user", "call", *ACTIVITIES, "SetCurrentActivity", "s", value)
    elif key == "activity.add":
        name = str((value or {}).get("name", "")).strip()
        if not name:
            return "Type a name first."
        run("busctl", "--user", "call", *ACTIVITIES, "AddActivity", "s", name[:60])
    elif key == "activity.remove" and len(found) > 1:
        current = bus_json("call", *ACTIVITIES, "CurrentActivity")
        if current and current[0] in found:
            run("busctl", "--user", "call", *ACTIVITIES, "RemoveActivity", "s", current[0])


def read_workspace():
    return [
        section("GENERAL", *rows("ws.single", "ws.tooltips", "ws.scrollbar", "ws.paste", "gfx.backend")),
        section("SIGNING IN AND OUT", *rows("ses.confirm", "ses.restore")),
        read_activities(),
    ] + read_services()


# ---------------------------------------------------------------- keyboard shortcuts

ACCEL = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")


def components():
    """{component id: (friendly name, [(action id, action name, current keys)])}"""
    config = ini(HOME / ".config/kglobalshortcutsrc")
    found = {}
    for group in config.sections():
        actions = []
        friendly = config[group].get("_k_friendly_name", group)
        for action, line in config[group].items():
            parts = line.split(",")
            if action != "_k_friendly_name" and len(parts) >= 3:
                keys = parts[0].replace("\\t", ", ")
                actions.append((action, parts[-1] or action, "" if keys == "none" else keys))
        if actions:
            found[group] = (friendly, sorted(actions, key=lambda a: a[1].lower()))
    return found


def read_shortcuts():
    found = components()
    if not found:
        return [section("", info("No shortcuts are registered yet"))]
    current = chosen("shortcuts", list(found), "kwin" if "kwin" in found else next(iter(found)))
    actions = found[current][1]
    return [
        section("SHOW SHORTCUTS FOR",
                select("keys.component", "App or part of the desktop", current,
                       sorted(((n, c) for c, (n, _) in found.items()), key=lambda p: p[0].lower())),
                select("keys.action", "Change this action", chosen("action", [a for a, _, _ in actions]),
                       [("Choose…", "")] + [(n, a) for a, n, _ in actions]),
                form("keys.set", "New keys", "Set", [("keys", "For example Meta+E; empty removes it", False)])),
        section("CURRENT KEYS", *[info(name, keys or "—") for _, name, keys in actions]),
    ]


def set_shortcut(key, value):
    found = components()
    current = chosen("shortcuts", list(found), "kwin")
    if key == "keys.component":
        choose("shortcuts", value, list(found))
        return
    if current not in found:
        return
    actions = {a: n for a, n, _ in found[current][1]}
    if key == "keys.action":
        choose("action", value, list(actions))
        return
    action = chosen("action", list(actions))
    if not action:
        return "Choose an action first."
    from PySide6.QtGui import QKeySequence
    text = str((value or {}).get("keys", "")).strip()
    combined = []
    if text:
        sequence = QKeySequence(text, QKeySequence.PortableText)
        if sequence.count() != 1 or sequence[0].key().value in (0, 0x01FFFFFF):
            return "Those keys were not understood. Try something like Meta+Shift+E."
        combined = [str(sequence[0].toCombined())]
    run("busctl", "--user", "call", *ACCEL, "setForeignShortcut", "asai", "4", current, action,
        found[current][0], actions[action], str(len(combined)), *combined)
    return "Shortcut saved."


# ---------------------------------------------------------------- window rules

RULES = {"maximise": ("Always maximised", {"maximizehoriz": "true", "maximizehorizrule": "3",
                                           "maximizevert": "true", "maximizevertrule": "3"}),
         "above": ("Always on top", {"above": "true", "aboverule": "2"}),
         "noborder": ("No title bar", {"noborder": "true", "noborderrule": "2"}),
         "alldesktops": ("On every desktop", {"desktops": "", "desktopsrule": "2"}),
         "minimised": ("Starts minimised", {"minimize": "true", "minimizerule": "3"})}


def rule_ids():
    return [r for r in kread("kwinrulesrc", "General", "rules").split(",") if r]


def read_rules():
    existing = [button(f"rule.remove.{r}", kread("kwinrulesrc", r, "Description", r), "Remove") for r in rule_ids()]
    return [
        section("NEW RULE",
                select("rule.kind", "Windows of the app should be", chosen("rule", list(RULES), "maximise"),
                       [(t, k) for k, (t, _) in RULES.items()]),
                form("rule.add", "For this app", "Add rule", [("app", "Window class, for example firefox", False)])),
        section("YOUR RULES", *(existing or [info("No rules yet")])),
    ]


def set_rules(key, value):
    ids = rule_ids()
    if key == "rule.kind":
        choose("rule", value, list(RULES))
        return
    if key == "rule.add":
        app = str((value or {}).get("app", "")).strip()
        if not re.fullmatch(r"[\w .-]{1,80}", app):
            return "Type the app's window class, for example firefox."
        kind = chosen("rule", list(RULES), "maximise")
        number = 1
        while f"kalos{number}" in ids:
            number += 1
        uid = f"kalos{number}"
        settings = dict(RULES[kind][1], Description=f"{app}: {RULES[kind][0].lower()}", wmclass=app, wmclassmatch="2")
        for name, setting in settings.items():
            kwrite("kwinrulesrc", uid, name, setting)
        ids.append(uid)
        message = "Rule added."
    else:
        uid = key.rsplit(".", 1)[1]
        if uid not in ids:
            return
        ids.remove(uid)
        run("kwriteconfig6", "--file", "kwinrulesrc", "--group", uid, "--delete-group", "--key", "Description")
        message = "Rule removed."
    kwrite("kwinrulesrc", "General", "rules", ",".join(ids))
    kwrite("kwinrulesrc", "General", "count", len(ids))
    kwin_reload()
    return message


# ---------------------------------------------------------------- file types

def read_filetypes():
    from more import applications, handlers
    apps = applications()
    types = sorted({m for e in apps.values() for m in e.get("MimeType", "").split(";") if "/" in m})
    current = chosen("mime", types, "text/plain" if "text/plain" in types else "")
    options = [(n, i) for n, i in handlers(apps, current)] if current else []
    return section("FILE TYPES",
                   select("mime.type", "File type", current, [(t, t) for t in types]),
                   select("mime.app", "Opens with", run("xdg-mime", "query", "default", current) if current else "", options))


def set_filetypes(key, value):
    from more import applications
    apps = applications()
    types = {m for e in apps.values() for m in e.get("MimeType", "").split(";") if "/" in m}
    current = chosen("mime", list(types), "text/plain")
    if key == "mime.type":
        choose("mime", value, list(types))
    elif key == "mime.app" and value in apps:
        run("xdg-mime", "default", value, current)


# ---------------------------------------------------------------- notifications per app

def noisy_apps():
    from more import applications
    return {i.removesuffix(".desktop"): e["Name"] for i, e in applications().items()}


def read_app_notifications():
    apps = noisy_apps()
    current = chosen("noteapp", list(apps), "firefox" if "firefox" in apps else "")
    on = read_key("plasmanotifyrc", f"Applications/{current}", "ShowPopups", "true") == "true"
    return section("PER APP",
                   select("noteapp.app", "App", current, sorted(((n, i) for i, n in apps.items()), key=lambda p: p[0].lower())),
                   current and toggle("noteapp.popups", "Show its popups", on))


def set_app_notifications(key, value):
    apps = noisy_apps()
    if key == "noteapp.app":
        choose("noteapp", value, list(apps))
    elif key == "noteapp.popups":
        current = chosen("noteapp", list(apps), "firefox")
        run("kwriteconfig6", "--notify", "--file", "plasmanotifyrc", "--group", "Applications", "--group", current,
            "--key", "ShowPopups", "--", "true" if value else "false")


# ---------------------------------------------------------------- region and language

def locales():
    return [line for line in run("locale", "-a").splitlines() if line and line != "POSIX"]


def offered_locales():
    try:
        text = Path("/usr/share/i18n/SUPPORTED").read_text()
    except OSError:
        return []
    return [line.split()[0] for line in text.splitlines() if line.endswith(" UTF-8") or line.endswith(".UTF-8 UTF-8")]


FORMATS = {"LANG": "Language and region", "LC_NUMERIC": "Numbers", "LC_TIME": "Dates and times",
           "LC_MONETARY": "Money", "LC_MEASUREMENT": "Measurement", "LC_PAPER": "Paper size"}


def read_region():
    have_now = locales()
    made = []
    for name, title in FORMATS.items():
        current = kread("plasma-localerc", "Formats", name)
        options = [("Same as system", "")] + [(l, l) for l in have_now]
        if current and current not in have_now:  # spelled differently from "locale -a", or since removed
            options.append((current, current))
        made.append(select(f"region.{name}", title, current, options))
    return [section("FORMATS", *made),
            section("ADD A LANGUAGE",
                    select("region.add", "Install support for", "", [("Choose…", "")] + [(l, l) for l in offered_locales()],
                           "Asks for permission. Sign out afterwards to use it."))]


def set_region(key, value):
    name = key.split(".", 1)[1]
    if name == "add" and value in offered_locales():
        return attempt(*ADMIN, "locale", value, ok="Language added.")
    if name in FORMATS:
        if value in locales():
            kwrite("plasma-localerc", "Formats", name, value)
        elif value == "":
            run("kwriteconfig6", "--file", "plasma-localerc", "--group", "Formats", "--key", name, "--delete")
        else:
            return
        return "Sign out and back in for this to apply."


# ---------------------------------------------------------------- storage, folders, removable drives

FOLDERS = {"DESKTOP": "Desktop", "DOCUMENTS": "Documents", "DOWNLOAD": "Downloads", "MUSIC": "Music",
           "PICTURES": "Pictures", "VIDEOS": "Videos"}


def read_storage():
    disks = []
    for line in run("df", "-h", "--output=target,used,size", "-x", "tmpfs", "-x", "devtmpfs", "-x", "efivarfs").splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 3:
            disks.append(info(" ".join(parts[:-2]), f"{parts[-2]} of {parts[-1]} used"))
    return [
        section("DISKS", *disks),
        section("REMOVABLE DRIVES", *rows("mount.on", "mount.login", "mount.plug", "mount.new")),
        section("YOUR FOLDERS", *[info(title, run("xdg-user-dir", k)) for k, title in FOLDERS.items()],
                select("folder.pick", "Move a folder setting", chosen("folder", list(FOLDERS), "DOWNLOAD"),
                       [(t, k) for k, t in FOLDERS.items()]),
                form("folder.set", "New location", "Set", [("path", "Full path of an existing folder", False)])),
    ]


def set_storage(key, value):
    if key == "folder.pick":
        choose("folder", value, list(FOLDERS))
    elif key == "folder.set":
        path = Path(str((value or {}).get("path", "")).strip()).expanduser()
        if not path.is_absolute() or not path.is_dir():
            return "That folder does not exist."
        run("xdg-user-dirs-update", "--set", chosen("folder", list(FOLDERS), "DOWNLOAD"), str(path))
        return "Folder set."


# ---------------------------------------------------------------- touchscreen, tablet, controllers

def input_devices():
    base = "/org/kde/KWin/InputDevice"
    names = bus_json("get-property", "org.kde.KWin", base, "org.kde.KWin.InputDeviceManager", "devicesSysNames") or []
    found = []
    for name in names:
        data = bus_json("call", "org.kde.KWin", f"{base}/{name}", "org.freedesktop.DBus.Properties", "GetAll",
                        "s", "org.kde.KWin.InputDevice")
        if data:
            found.append((name, {k: v["data"] for k, v in data[0].items()}))
    return found


def controllers():
    names = []
    for node in sorted(Path("/sys/class/input").glob("js*")):
        try:
            names.append((node / "device/name").read_text().strip())
        except OSError:
            pass
    return names


def read_devices():
    sections = []
    for title, flag in (("TOUCHSCREEN", "touch"), ("DRAWING TABLET", "tabletTool"), ("TABLET BUTTONS", "tabletPad")):
        made = []
        for name, p in input_devices():
            if p.get(flag):
                made.append(toggle(f"dev.on.{name}", p.get("name", name), p.get("enabled", True), "Use this device"))
                if flag == "tabletTool" and p.get("supportsLeftHanded"):
                    made.append(toggle(f"dev.left.{name}", "Left-handed", p.get("leftHanded")))
        sections.append(section(title, *(made or [info("None connected")])))
    sections.append(section("GAME CONTROLLERS", *([info(n, "Connected") for n in controllers()] or [info("None connected")])))
    return sections


def set_device(key, value):
    _, what, name = key.split(".", 2)
    if name in [n for n, _ in input_devices()] and what in ("on", "left"):
        run("busctl", "--user", "set-property", "org.kde.KWin", f"/org/kde/KWin/InputDevice/{name}",
            "org.kde.KWin.InputDevice", "enabled" if what == "on" else "leftHanded", "b", "true" if value else "false")


# ---------------------------------------------------------------- login screen

def read_login():
    config = ini("/etc/sddm.conf.d/10-live.conf")
    mine = ini("/etc/sddm.conf.d/90-kalos-settings.conf")
    auto = mine.get("Autologin", "User", fallback=config.get("Autologin", "User", fallback=""))
    themes = installed("sddm/themes", "Main.qml")
    theme = mine.get("Theme", "Current", fallback="kalos")
    picture = login_picture(theme)
    view = section("VIEW LOGIN SCREEN",
                   {"type": "preview", "title": "", "value": picture} if picture else
                   info("This design cannot be previewed"),
                   button("login.view", "A picture of the screen as it is set now", "Refresh"))
    return [view, section("LOGIN SCREEN",
                    select("login.theme", "Design", theme, [(t, t) for t in themes], "Asks for permission"),
                    select("login.auto", "Sign in automatically as", auto,
                           [("Nobody", "")] + [(u, u) for u in user_names()], "Applies from the next start"))]


def login_picture(theme):
    """A fresh picture of the theme, as a file URL, or "" if it could not be drawn."""
    cache = HOME / ".cache/kalos"
    cache.mkdir(parents=True, exist_ok=True)
    for old in cache.glob("login-*.png"):
        old.unlink(missing_ok=True)
    import time
    target = cache / f"login-{time.time_ns()}.png"  # a new name, so the old picture is not reused
    run("python", str(Path(__file__).with_name("preview.py")), theme, str(target), timeout=20)
    return target.as_uri() if target.is_file() else ""


def user_names():
    import pwd
    return [u.pw_name for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000]


def set_login(key, value):
    if key == "login.view":
        return None  # the page is read again afterwards, which redraws the picture
    if key == "login.theme" and value in installed("sddm/themes", "Main.qml"):
        return attempt(*ADMIN, "login-theme", value, ok="Login screen changed.")
    if key == "login.auto" and (value == "" or value in user_names()):
        return attempt(*ADMIN, "autologin", value, ok="Saved.")


# ---------------------------------------------------------------- network connections, proxy, hotspot

def connections():
    found = {}
    for line in run("nmcli", "-t", "-f", "UUID,TYPE,ACTIVE,NAME", "connection", "show").splitlines():
        parts = line.split(":", 3)
        if len(parts) == 4 and parts[1] != "loopback":
            found[parts[0]] = (parts[3].replace("\\:", ":"), parts[1], parts[2] == "yes")
    return found


def read_connections():
    found = connections()
    current = chosen("connection", list(found), next(iter(found), ""))
    sections = []
    if current:
        get = lambda field: run("nmcli", "-g", field, "connection", "show", "uuid", current)
        sections.append(section(
            "SAVED CONNECTIONS",
            select("con.pick", "Connection", current, [(n, i) for i, (n, _, _) in found.items()]),
            toggle("con.up", "Connected", found[current][2]),
            toggle("con.auto", "Connect automatically", get("connection.autoconnect") == "yes"),
            segmented("con.metered", "Metered", get("connection.metered") or "unknown",
                      [("Automatic", "unknown"), ("Yes", "yes"), ("No", "no")]),
            segmented("con.method", "Addresses", get("ipv4.method"), [("Automatic", "auto"), ("Manual", "manual")]),
            form("con.manual", "Manual address", "Apply",
                 [("address", "Address, e.g. 192.168.1.20/24", False), ("gateway", "Gateway", False), ("dns", "DNS servers", False)],
                 "Now: " + (get("ipv4.addresses") or "automatic")),
            button("con.forget", "Forget this connection", "Forget"),
        ))
    sections.append(section("VPN", form("vpn.import", "Add a WireGuard or OpenVPN file", "Import",
                                        [("path", "Full path to a .conf or .ovpn file", False)])))
    sections.append(section("MOBILE BROADBAND", form("gsm.add", "Add a mobile connection", "Add",
                                                     [("apn", "Access point name (APN)", False)])))
    sections.append(section("HOTSPOT", form("hot.start", "Share over Wi-Fi", "Start",
                                            [("ssid", "Network name", False), ("password", "Password (8 or more)", True)],
                                            "Needs a Wi-Fi adapter")))
    return sections


def set_connection(key, value):
    found = connections()
    current = chosen("connection", list(found), next(iter(found), ""))
    values = value if isinstance(value, dict) else {}
    if key == "con.pick":
        choose("connection", value, list(found))
    elif key == "vpn.import":
        path = Path(str(values.get("path", "")).strip()).expanduser()
        kind = {".conf": "wireguard", ".ovpn": "openvpn"}.get(path.suffix.lower())
        if not kind or not path.is_file():
            return "Give a .conf (WireGuard) or .ovpn (OpenVPN) file."
        return attempt("nmcli", "connection", "import", "type", kind, "file", str(path), ok="VPN added.")
    elif key == "gsm.add":
        apn = str(values.get("apn", "")).strip()
        if not re.fullmatch(r"[\w.-]{1,100}", apn):
            return "Type the access point name your provider gave you."
        return attempt("nmcli", "connection", "add", "type", "gsm", "ifname", "*", "con-name", apn, "apn", apn, ok="Added.")
    elif key == "hot.start":
        ssid, password = str(values.get("ssid", "")).strip(), str(values.get("password", ""))
        if not ssid or len(password) < 8:
            return "A hotspot needs a name and a password of 8 or more characters."
        return attempt("nmcli", "--ask", "device", "wifi", "hotspot", "ssid", ssid, text=password + "\n",
                       ok="Hotspot started.", failed="Could not start the hotspot.")
    elif current not in found:
        return
    elif key == "con.up":
        return attempt("nmcli", "connection", "up" if value else "down", "uuid", current, ok="Done.")
    elif key == "con.auto":
        return attempt("nmcli", "connection", "modify", "uuid", current, "connection.autoconnect", "yes" if value else "no")
    elif key == "con.metered" and value in ("unknown", "yes", "no"):
        return attempt("nmcli", "connection", "modify", "uuid", current, "connection.metered", value)
    elif key == "con.method" and value == "auto":
        return attempt("nmcli", "connection", "modify", "uuid", current, "ipv4.method", "auto",
                       "ipv4.addresses", "", "ipv4.gateway", "", "ipv4.dns", "")
    elif key == "con.method":
        return "Fill in the manual address below and press Apply."
    elif key == "con.manual":
        import ipaddress
        try:
            address = str(ipaddress.ip_interface(str(values.get("address", "")).strip()))
            gateway = str(ipaddress.ip_address(str(values.get("gateway", "")).strip()))
            dns = " ".join(str(ipaddress.ip_address(d)) for d in re.split(r"[ ,]+", str(values.get("dns", "")).strip()) if d)
        except ValueError:
            return "Those addresses are not valid."
        return attempt("nmcli", "connection", "modify", "uuid", current, "ipv4.method", "manual",
                       "ipv4.addresses", address, "ipv4.gateway", gateway, "ipv4.dns", dns, ok="Saved. Reconnect to use it.")
    elif key == "con.forget":
        return attempt("nmcli", "connection", "delete", "uuid", current, ok="Forgotten.")


def read_proxy():
    kind = kread("kioslaverc", "Proxy Settings", "ProxyType", "0")
    server = kread("kioslaverc", "Proxy Settings", "httpProxy")
    return [section("PROXY",
                    segmented("proxy.type", "Use a proxy", kind, [("No", "0"), ("Manual", "1"), ("Detect", "3"), ("System", "4")]),
                    form("proxy.server", "Manual proxy", "Save", [("server", "http://host:port", False)], "Now: " + (server or "none")))]


def set_proxy(key, value):
    if key == "proxy.type" and value in ("0", "1", "3", "4"):
        kwrite("kioslaverc", "Proxy Settings", "ProxyType", value)
    elif key == "proxy.server":
        server = str((value or {}).get("server", "")).strip()
        if not re.fullmatch(r"(https?://)?[\w.-]+:\d{1,5}", server):
            return "Use the form http://host:port"
        for name in ("httpProxy", "httpsProxy", "ftpProxy"):
            kwrite("kioslaverc", "Proxy Settings", name, server)
        kwrite("kioslaverc", "Proxy Settings", "ProxyType", "1")
    run("busctl", "--user", "emit", "/KIO/Scheduler", "org.kde.KIO.Scheduler", "reparseSlaveConfiguration", "s", "")


# ---------------------------------------------------------------- bluetooth

def bt_devices():
    found = {}
    for line in run("bluetoothctl", "devices", timeout=8).splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == "Device":
            found[parts[1]] = parts[2]
    return found


def read_bluetooth():
    if not have("bluetoothctl"):
        return [section("", info("Bluetooth support is not installed", "", "It is included from the next build"))]
    adapter = run("bluetoothctl", "show", timeout=8)
    if not adapter:
        return [section("", info("No Bluetooth adapter found"))]
    sections = [section("ADAPTER", toggle("bt.power", "Bluetooth", "Powered: yes" in adapter),
                        toggle("bt.visible", "Visible to other devices", "Discoverable: yes" in adapter),
                        button("bt.scan", "Look for devices", "Search", "Takes about 10 seconds"))]
    for address, name in bt_devices().items():
        details = run("bluetoothctl", "info", address, timeout=8)
        paired = "Paired: yes" in details
        sections.append(section(
            name,
            paired and toggle(f"bt.connect.{address}", "Connected", "Connected: yes" in details),
            not paired and button(f"bt.pair.{address}", "Not paired", "Pair"),
            button(f"bt.remove.{address}", "Forget this device", "Forget"),
        ))
    return sections


def set_bluetooth(key, value):
    parts = key.split(".")
    if key in ("bt.power", "bt.visible"):
        run("bluetoothctl", "power" if key == "bt.power" else "discoverable", "on" if value else "off", timeout=10)
    elif key == "bt.scan":
        run("bluetoothctl", "--timeout", "10", "scan", "on", timeout=20)
        return f"Found {len(bt_devices())} device(s)."
    elif len(parts) == 3 and parts[2] in bt_devices():
        address = parts[2]
        if parts[1] == "connect":
            return attempt("bluetoothctl", "connect" if value else "disconnect", address, ok="Done.")
        if parts[1] == "pair":
            result = attempt("bluetoothctl", "--agent", "NoInputNoOutput", "pair", address, ok="Paired.", failed="Pairing failed.")
            run("bluetoothctl", "trust", address, timeout=8)
            return result
        if parts[1] == "remove":
            return attempt("bluetoothctl", "remove", address, ok="Forgotten.")


# ---------------------------------------------------------------- printers

def printers():
    return [line.split()[1] for line in run("lpstat", "-p", timeout=8).splitlines() if line.startswith("printer ")]


def found_printers():
    return [line.split()[1] for line in run("lpinfo", "--include-schemes", "dnssd,ipp,ipps,usb", "-v", timeout=25).splitlines()
            if len(line.split()) > 1 and "://" in line.split()[1]]


def read_printers():
    if not have("lpstat"):
        return [section("", info("Printing support is not installed", "", "It is included from the next build"))]
    names = printers()
    default = run("lpstat", "-d", timeout=8).rsplit(": ", 1)[-1]
    sections = [section("YOUR PRINTERS",
                        *([select("print.default", "Default printer", default, [(n, n) for n in names])] +
                          [button(f"print.test.{n}", n, "Test page") for n in names] +
                          [button(f"print.remove.{n}", f"Remove {n}", "Remove") for n in names]
                          if names else [info("No printers added yet")]))]
    sections.append(section("ADD A PRINTER",
                            form("print.add", "Driverless printer (network or USB)", "Add",
                                 [("name", "Name for it", False), ("uri", "Address, e.g. ipp://192.168.1.9/ipp/print", False)],
                                 "Asks for permission"),
                            button("print.find", "Find printers", "Search")))
    return sections


def set_printers(key, value):
    parts = key.split(".", 2)
    values = value if isinstance(value, dict) else {}
    if key == "print.default" and value in printers():
        run("lpoptions", "-d", value)
    elif key == "print.find":
        found = found_printers()
        return "Found: " + ", ".join(found) if found else "No printers found."
    elif key == "print.add":
        name, uri = str(values.get("name", "")).strip(), str(values.get("uri", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", name) or not re.fullmatch(r"(ipps?|dnssd|usb|socket|lpd)://\S{1,300}", uri):
            return "Use letters, digits, - or _ for the name, and an address such as ipp://…"
        return attempt("pkexec", "/usr/bin/lpadmin", "-p", name, "-v", uri, "-m", "everywhere", "-E", ok="Printer added.")
    elif len(parts) == 3 and parts[2] in printers():
        if parts[1] == "test":
            return attempt("lp", "-d", parts[2], "/usr/share/cups/data/default-testpage.pdf", ok="Test page sent.")
        if parts[1] == "remove":
            return attempt("pkexec", "/usr/bin/lpadmin", "-x", parts[2], ok="Printer removed.")


# ---------------------------------------------------------------- display extras

def screens():
    import json
    try:
        return json.loads(run("kscreen-doctor", "-j"))["outputs"]
    except (ValueError, KeyError):
        return []


# A virtual machine's pointer reports where it is on the monitor, and KWin does not turn that with
# the picture, so clicks land in the wrong place on a rotated screen. kscreen rotation: matrix.
TURNED = {1: "1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1",     # normal
          2: "0,-1,1,0,1,0,0,0,0,0,1,0,0,0,0,1",    # left
          4: "-1,0,1,0,0,-1,1,0,0,0,1,0,0,0,0,1",   # upside down
          8: "0,1,0,0,-1,0,1,0,0,0,1,0,0,0,0,1"}    # right


def align_pointer():
    """Turn a virtual machine's absolute pointer to match the (single) screen."""
    if run("systemd-detect-virt") in ("", "none"):
        return
    on = [o for o in screens() if o.get("enabled")]
    matrix = TURNED.get(on[0].get("rotation"), TURNED[1]) if len(on) == 1 else TURNED[1]
    for name, p in input_devices():
        if p.get("pointer") and p.get("supportsCalibrationMatrix") and not (p.get("touch") or p.get("tabletTool")):
            run("busctl", "--user", "set-property", "org.kde.KWin", f"/org/kde/KWin/InputDevice/{name}",
                "org.kde.KWin.InputDevice", "calibrationMatrix", "s", "--", matrix)


def read_screens():
    made = []
    outputs = [o for o in screens() if o.get("connected", True)]
    for o in outputs:
        name = o["name"]
        size = next((m["size"] for m in o.get("modes", []) if m["id"] == o.get("currentModeId")), None)
        rates = {m["id"]: f"{m['refreshRate']:.0f} Hz" for m in o.get("modes", []) if m["size"] == size}
        made.append(section(
            f"SCREEN  ·  {name}",
            len(outputs) > 1 and toggle(f"screen.on.{name}", "Use this screen", o.get("enabled")),
            len(outputs) > 1 and button(f"screen.primary.{name}", "Main screen", "Make main"),
            segmented(f"screen.rotate.{name}", "Rotation", {1: "none", 2: "left", 4: "inverted", 8: "right"}.get(o.get("rotation"), "none"),
                      [("Normal", "none"), ("Left", "left"), ("Right", "right"), ("Upside down", "inverted")]),
            len(rates) > 1 and select(f"screen.rate.{name}", "Refresh rate", o.get("currentModeId"), [(r, i) for i, r in rates.items()]),
            len(outputs) > 1 and form(f"screen.pos.{name}", "Position", "Move", [("x", "x", False), ("y", "y", False)],
                                      f"Now {o.get('pos', {}).get('x', 0)}, {o.get('pos', {}).get('y', 0)}"),
        ))
    made.append(section("NIGHT LIGHT", *rows("night.mode")))
    return made


def set_screen(key, value):
    _, what, name = key.split(".", 2)
    outputs = {o["name"]: o for o in screens()}
    if name not in outputs:
        return
    if what == "on":
        if not value and sum(bool(o.get("enabled")) for o in outputs.values()) < 2:
            return "The only screen cannot be turned off."
        run("kscreen-doctor", f"output.{name}.{'enable' if value else 'disable'}")
        align_pointer()
    elif what == "primary":
        run("kscreen-doctor", f"output.{name}.primary")
    elif what == "rate" and value in {m["id"] for m in outputs[name].get("modes", [])}:
        run("kscreen-doctor", f"output.{name}.mode.{value}")
    elif what == "pos":
        try:
            x, y = int(value["x"]), int(value["y"])
        except (KeyError, TypeError, ValueError):
            return "Positions are whole numbers."
        run("kscreen-doctor", f"output.{name}.position.{x},{y}")


# ---------------------------------------------------------------- the KalOS launcher

LAUNCHER = {  # setting: (widget config name, default)
    "size": ("size", 1), "allView": ("allView", "list"), "showFrequent": ("showFrequent", True),
    "showPower": ("showPower", True),
}
LAUNCHER_PINNED = ("org.kalos.files.desktop,firefox.desktop,org.kalos.settings.desktop,org.kalos.packages.desktop,"
                   "org.kde.konsole.desktop,org.kde.kate.desktop")


def plasma(script):
    data = bus_json("call", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript", "s", script)
    return data[0] if data else ""


def each_launcher(body):
    return ('panels().forEach(function (p) { p.widgets("org.kalos.launcher").forEach(function (w) {'
            'w.currentConfigGroup = ["General"];' + body + '}); });')


def launcher_config():
    """What the widget has stored, or None if there is no KalOS launcher on a panel."""
    import json
    names = [name for name, _ in LAUNCHER.values()] + ["pinned"]
    out = plasma(f"var out = null; " + each_launcher(
        f"out = {{}}; {json.dumps(names)}.forEach(function (n) {{ out[n] = String(w.readConfig(n, '')); }});")
        + " print(JSON.stringify(out));")
    try:
        return json.loads(out)
    except ValueError:
        return None


def menu_apps():
    from more import applications
    return {i: e["Name"] for i, e in applications().items()}


def read_launcher():
    stored = launcher_config()
    if stored is None:
        return [section("", info("The KalOS Launcher is not on a panel"))]
    value = {key: stored.get(name) or str(default) for key, (name, default) in LAUNCHER.items()}
    pinned = [p for p in (stored.get("pinned") or LAUNCHER_PINNED).split(",") if p]
    apps = menu_apps()
    return [
        section("LAYOUT",
                segmented("launcher.size", "Size", int(value["size"]), [("Compact", 0), ("Normal", 1), ("Large", 2)]),
                segmented("launcher.allView", "All apps as", value["allView"], [("List", "list"), ("Grid", "grid")]),
                toggle("launcher.showFrequent", "Show apps used often", value["showFrequent"].lower() == "true"),
                toggle("launcher.showPower", "Show power buttons", value["showPower"].lower() == "true"),
                button("launcher.forget", "Usage history", "Clear", "What “used often” is based on")),
        section("PINNED APPS",
                *[button(f"launcher.unpin.{p}", apps.get(p, p), "Unpin") for p in pinned if p in apps],
                *[button(f"launcher.up.{p}", f"Move {apps[p]} first", "Move") for p in pinned[1:] if p in apps],
                select("launcher.pin", "Pin another app", "", [("Choose…", "")] + sorted(
                    ((n, i) for i, n in apps.items() if i not in pinned), key=lambda a: a[0].lower())),
                button("launcher.reset", "Pinned apps", "Reset", "Back to the ones KalOS starts with")),
    ]


def set_launcher(key, value):
    import json
    parts = key.split(".", 2)
    name = parts[1]
    stored = launcher_config()
    if stored is None:
        return
    pinned = [p for p in (stored.get("pinned") or LAUNCHER_PINNED).split(",") if p]

    def write(option, setting):
        plasma(each_launcher(f"w.writeConfig({json.dumps(option)}, {json.dumps(setting)}); w.reloadConfig();"))

    if name == "size" and value in (0, 1, 2):
        write("size", value)
    elif name == "allView" and value in ("list", "grid"):
        write("allView", value)
    elif name in ("showFrequent", "showPower"):
        write(name, bool(value))
    elif name == "forget":
        write("used", "{}")
        return "History cleared."
    elif name == "reset":
        write("pinned", LAUNCHER_PINNED.split(","))
    elif name == "pin" and value in menu_apps() and value not in pinned:
        write("pinned", pinned + [value])
    elif name in ("unpin", "up") and len(parts) == 3 and parts[2] in pinned:
        rest = [p for p in pinned if p != parts[2]]
        write("pinned", rest if name == "unpin" else [parts[2]] + rest)


# ---------------------------------------------------------------- pages and additions

def table(*groups):
    return lambda: [section(title, *rows(*keys)) for title, keys in groups]


def joined(*readers):
    def read():
        out = []
        for reader in readers:
            result = reader()
            out += result if isinstance(result, list) else [result]
        return out
    return read


PAGES = {
    "launcher": read_launcher,
    "bluetooth": read_bluetooth,
    "printers": read_printers,
    "devices": read_devices,
    "look": joined(read_look, read_pictures),
    "fonts": read_fonts,
    "shortcuts": read_shortcuts,
    "behaviour": joined(
        table(("WINDOW ACTIONS", ["wina.raise", "wina.snap", "wina.dialogs"]),
              ("ALT+TAB", ["tab.layout", "tab.minimised", "tab.desktop"]),
              ("SCREEN CORNERS", ["edge.TopLeft", "edge.TopRight", "edge.BottomLeft", "edge.BottomRight"]),
              ("OLDER (X11) APPS", ["xw.keys"])),
        read_rules),
    "effects": read_effects,
    "workspace": read_workspace,
    "search": table(("FILE SEARCH", ["search.index", "search.content"]), ("SEARCH BOX", ["search.free", "search.history"]),
                    ("WEB SEARCH", ["web.on", "web.default"]), ("PRIVACY", ["recent.keep", "recent.months", "fb.level"])),
    "region": joined(read_region, table(("SPELLING", ["spell.auto", "spell.skipcaps", "spell.lang"]))),
    "storage": read_storage,
    "login": read_login,
}
EXTRAS = {
    "network": joined(read_connections, read_proxy),
    "display": read_screens,
    "power": table(("MORE", ["pow.idle", "pow.idlebat", "pow.button", "pow.lid", "pow.dim"])),
    "keyboard": table(("KEYS", ["kbd.model", "kbd.caps", "vk.kind"])),
    "accessibility": table(("MORE HELP", ["acc.mousekeys", "acc.bell", "acc.locate", "acc.track", "acc.colour", "acc.colourkind"])),
    "notifications": joined(table(("POPUPS", ["note.position", "note.low", "note.mirror"])), read_app_notifications),
    "apps": read_filetypes,
}
SETTERS = {"launcher": set_launcher, "look": set_look, "fonts": set_fonts, "pic": set_pictures, "plug": set_plugin, "svc": set_service,
           "activity": set_activity, "keys": set_shortcut, "rule": set_rules, "mime": set_filetypes,
           "noteapp": set_app_notifications, "region": set_region, "folder": set_storage, "dev": set_device,
           "login": set_login, "con": set_connection, "vpn": set_connection, "gsm": set_connection,
           "hot": set_connection, "proxy": set_proxy, "bt": set_bluetooth, "print": set_printers, "screen": set_screen}


def change(key, value):
    """None if the key is not ours, otherwise (True, message)."""
    if key in OPTIONS:
        return True, set_option(key, value)
    setter = SETTERS.get(key.split(".", 1)[0])
    return (True, setter(key, value)) if setter else None
