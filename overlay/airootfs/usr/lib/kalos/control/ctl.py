"""Backend for the KalOS Control Center widget.

usage: ctl.py status
       ctl.py set volume|brightness 0-100
       ctl.py toggle mute|mic|wifi|bluetooth|night
Every command prints the resulting state as JSON.
"""
import glob
import json
import re
import subprocess
import sys

SINK, SOURCE = "@DEFAULT_AUDIO_SINK@", "@DEFAULT_AUDIO_SOURCE@"
SCREENS = ("org.kde.ScreenBrightness", "/org/kde/ScreenBrightness")
NIGHT = ("org.kde.KWin", "/org/kde/KWin/NightLight", "org.kde.KWin.NightLight")


def run(*command):
    """Output of a command, or "" if it is missing, fails or hangs."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def prop(service, path, interface, name):
    out = run("busctl", "--user", "--json=short", "get-property", service, path, interface, name)
    return json.loads(out)["data"] if out else None


def audio(target):
    match = re.match(r"Volume: ([\d.]+)( \[MUTED\])?", run("wpctl", "get-volume", target))
    return (round(float(match[1]) * 100), bool(match[2])) if match else (None, False)


def screens():
    for name in prop(*SCREENS, "org.kde.ScreenBrightness", "DisplaysDBusNames") or []:
        path = f"{SCREENS[1]}/{name}"
        yield path, "org.kde.ScreenBrightness.Display"


def brightness():
    for path, interface in screens():
        value = prop(SCREENS[0], path, interface, "Brightness")
        top = prop(SCREENS[0], path, interface, "MaxBrightness")
        if value is not None and top:
            return round(value * 100 / top)
    return None


def wifi():
    present = any(line == "wifi" for line in run("nmcli", "-t", "-f", "TYPE", "device").splitlines())
    return {"present": present, "on": present and run("nmcli", "radio", "wifi") == "enabled"}


def bluetooth():
    present = bool(glob.glob("/sys/class/bluetooth/hci*"))
    blocked = "yes" in run("rfkill", "-n", "-o", "SOFT", "list", "bluetooth").replace("blocked", "yes").split()
    return {"present": present, "on": present and not blocked}


def status():
    volume, muted = audio(SINK)
    mic, mic_muted = audio(SOURCE)
    return {
        "volume": volume, "muted": muted,
        "mic": mic, "micMuted": mic_muted,
        "brightness": brightness(),
        "wifi": wifi(), "bluetooth": bluetooth(),
        "night": bool(prop(*NIGHT, "enabled")),
    }


def set_level(what, percent):
    if what == "volume":
        run("wpctl", "set-volume", SINK, f"{max(0, min(100, percent))}%")
    elif what == "brightness":
        percent = max(5, min(100, percent))  # never fully black
        for path, interface in screens():
            top = prop(SCREENS[0], path, interface, "MaxBrightness")
            run("busctl", "--user", "call", SCREENS[0], path, interface, "SetBrightness",
                "iu", str(top * percent // 100), "0")


def toggle(what):
    if what in ("mute", "mic"):
        run("wpctl", "set-mute", SINK if what == "mute" else SOURCE, "toggle")
    elif what == "wifi":
        run("nmcli", "radio", "wifi", "off" if wifi()["on"] else "on")
    elif what == "bluetooth":
        run("rfkill", "block" if bluetooth()["on"] else "unblock", "bluetooth")
    elif what == "night":
        turn_on = not prop(*NIGHT, "enabled")
        write = ("kwriteconfig6", "--notify", "--file", "kwinrc", "--group", "NightColor", "--key")
        run(*write, "Mode", "Constant")  # tint right away, not only after sunset
        run(*write, "Active", "true" if turn_on else "false")


def main(args):
    if args[:1] == ["set"] and len(args) == 3 and args[2].isdigit():
        set_level(args[1], int(args[2]))
    elif args[:1] == ["toggle"] and len(args) == 2:
        toggle(args[1])
    elif args != ["status"]:
        sys.exit(__doc__)
    print(json.dumps(status()))


if __name__ == "__main__":
    main(sys.argv[1:])
