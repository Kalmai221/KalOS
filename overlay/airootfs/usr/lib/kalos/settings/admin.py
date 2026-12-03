"""The few changes KalOS Settings makes as administrator. Run through pkexec, so the password window
asks first. Each action checks its own argument; nothing else is accepted.

usage: admin.py locale NAME | login-theme NAME | autologin USER-or-empty
"""
import pwd
import re
import subprocess
import sys
from configparser import ConfigParser
from pathlib import Path

SDDM = Path("/etc/sddm.conf.d/90-kalos-settings.conf")


def sddm(section, values):
    config = ConfigParser(interpolation=None)
    config.optionxform = str
    config.read(SDDM)
    config[section] = values
    SDDM.parent.mkdir(parents=True, exist_ok=True)
    with SDDM.open("w") as handle:
        config.write(handle, space_around_delimiters=False)
    SDDM.chmod(0o644)


def add_locale(name):
    supported = Path("/usr/share/i18n/SUPPORTED").read_text().splitlines()
    line = next((l for l in supported if l.split() and l.split()[0] == name and l.endswith("UTF-8")), None)
    if not line:
        sys.exit("Unknown language")
    config = Path("/etc/locale.gen")
    lines = config.read_text().splitlines() if config.exists() else []
    if line not in lines:
        config.write_text("\n".join(lines + [line]) + "\n")
    sys.exit(subprocess.run(["/usr/bin/locale-gen"]).returncode)


def multilib(name):
    """Switch on Arch's 32-bit repository and install the one thing that needs it."""
    if name != "steam":
        sys.exit("Not a multilib package KalOS knows")
    config = Path("/etc/pacman.conf")
    text = re.sub(r"(?m)^#\[multilib\]\n#(Include.*)$", r"[multilib]\n\1", config.read_text())
    config.write_text(text)
    sys.exit(subprocess.run(["/usr/bin/pacman", "-Sy", "--noconfirm", "--needed", "--", name]).returncode)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    action, value = sys.argv[1], sys.argv[2]
    if action == "multilib":
        multilib(value)
    elif action == "locale":
        add_locale(value)
    elif action == "login-theme":
        if not re.fullmatch(r"[\w.-]+", value) or not Path("/usr/share/sddm/themes", value, "Main.qml").is_file():
            sys.exit("Unknown theme")
        sddm("Theme", {"Current": value})
    elif action == "autologin":
        if value and value not in [u.pw_name for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000]:
            sys.exit("Unknown account")
        sddm("Autologin", {"User": value, "Session": "kalos" if value else ""})
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
