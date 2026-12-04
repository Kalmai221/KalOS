"""The KalOS installer engine, run by the graphical installer (gui.py).

It puts KalOS on a disk, creates your account and makes the disk bootable. The live and offline
ISOs carry the whole system and copy it (then take out what only belongs on a live system). The
installer ISO carries only this installer: it downloads Arch from the pinned snapshot and KalOS's
own packages from the GitHub release of the version the ISO was built as.
It ERASES THE WHOLE DISK it is given.

usage: engine.py disks                 list the disks and whether each can be used (JSON)
       engine.py install [--dry-run]   read the choices as JSON on standard input (needs root)

Progress is printed as "@@percent message". Everything else goes to /var/log/kalos-install.log.
The password only ever travels on standard input and is never logged.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import catalog  # noqa: E402

SOURCE = Path(os.environ.get("KALOS_INSTALL_SOURCE", "/run/archiso/airootfs"))
LIVE_MEDIUM = Path("/run/archiso/bootmnt")
# Only on the installer ISO: what to download. Its presence is what makes this a download install.
PACKAGE_LIST = Path("/usr/share/kalos/install-packages.list")
INSTALLER_ONLY = Path("/etc/kalos-installer-only")   # installer and offline ISOs: no desktop to try
LOCAL_REPO = Path("/usr/share/kalos/repo")           # test builds carry KalOS instead of downloading it
RELEASES = "https://github.com/Kalmai221/KalOS/releases/download"
TARGET = Path("/mnt/kalos-target")
LOG = Path("/var/log/kalos-install.log")
# Only for testing on a disk image: allows loop devices and a computer that is not a live system.
TEST = os.environ.get("KALOS_INSTALL_TEST") == "1"
MIN_BYTES = 20 * 1000 ** 3

FILESYSTEMS = ("ext4", "btrfs")
KEYBOARDS = {  # layout: (name, console keymap)
    "us": ("English (US)", "us"), "gb": ("English (UK)", "uk"), "de": ("German", "de-latin1"),
    "fr": ("French", "fr"), "es": ("Spanish", "es"), "it": ("Italian", "it"),
    "pt": ("Portuguese", "pt-latin1"), "se": ("Swedish", "sv-latin1"),
}
DEFAULTS = {"disk": "", "filesystem": "ext4", "hostname": "kalos", "username": "", "fullname": "",
            "password": "", "autologin": False, "timezone": "UTC", "locale": "en_GB.UTF-8", "keyboard": "us",
            "apps": catalog.DEFAULT}


class InstallError(Exception):
    pass


def downloading():
    return PACKAGE_LIST.is_file()


def version():
    """The KalOS version of this ISO."""
    try:
        return json.loads(Path("/usr/share/kalos/release.json").read_text())["version"]
    except (OSError, ValueError, KeyError):
        return ""


def kalos_server():
    return f"file://{LOCAL_REPO}" if LOCAL_REPO.is_dir() else f"{RELEASES}/v{version()}"


# ---------------------------------------------------------------- questions both installers ask

def firmware():
    return "uefi" if Path("/sys/firmware/efi").is_dir() else "bios"


def output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def block_devices():
    try:
        return json.loads(output("lsblk", "-J", "-b", "-o", "PATH,SIZE,TYPE,MODEL,RM,RO,MOUNTPOINTS"))["blockdevices"]
    except (ValueError, KeyError):
        return []


def mounted(device):
    """Mount points of a device and everything on it."""
    points = [p for p in device.get("mountpoints") or [] if p]
    for child in device.get("children") or []:
        points += mounted(child)
    return points


def human(size):
    return f"{size / 1e9:.0f} GB" if size >= 1e9 else f"{size / 1e6:.0f} MB"


def disks():
    """Every disk, with the reason it cannot be used (or "")."""
    found = []
    for device in block_devices():
        if device["type"] != "disk" and not (TEST and device["type"] == "loop"):
            continue
        if re.match(r"/dev/(zram|ram|fd|sr)", device["path"]) or not int(device.get("size") or 0):
            continue
        points = mounted(device)
        problem = ""
        if any(p.startswith("/run/archiso") for p in points):
            problem = "KalOS is running from this disk"
        elif device.get("ro"):
            problem = "Read-only"
        elif points:
            problem = "In use (a part of it is mounted)"
        elif int(device["size"]) < MIN_BYTES:
            problem = f"Too small (KalOS needs {human(MIN_BYTES)})"
        found.append({"path": device["path"], "size": int(device["size"]), "sizeText": human(int(device["size"])),
                      "model": (device.get("model") or "Disk").strip(), "removable": bool(device.get("rm")),
                      "problem": problem})
    return found


def time_zones():
    zones = output("timedatectl", "list-timezones").splitlines()
    if not zones:
        table = Path("/usr/share/zoneinfo/zone1970.tab")
        if table.is_file():
            zones = sorted(line.split("\t")[2] for line in table.read_text().splitlines() if line and line[0] != "#")
    return zones if "UTC" in zones else ["UTC"] + zones


def locales():
    try:
        lines = Path("/usr/share/i18n/SUPPORTED").read_text().splitlines()
    except OSError:
        return [DEFAULTS["locale"]]
    return [line.split()[0] for line in lines if line.endswith(" UTF-8") and line.split()[0].endswith(".UTF-8")]


SYSTEM_BYTES = 8 * 1000 ** 3  # KalOS itself, with room to work


def needed_bytes(apps):
    """How big a disk must be for these choices."""
    extra = sum(catalog.APPS[a]["size"] for a in apps if a in catalog.APPS and not catalog.APPS[a]["included"])
    return max(MIN_BYTES, SYSTEM_BYTES + int(extra * 1.5) * 1000 ** 2)


def checks(choices):
    """Things worth knowing before starting: [{"level": "ok"|"warning", "title", "text"}]."""
    found = []

    def add(level, title, text):
        found.append({"level": level, "title": title, "text": text})

    apps = choices.get("apps") or []
    disk = next((d for d in disks() if d["path"] == choices.get("disk")), None)
    if disk:
        add("ok", "Storage", f"{disk['sizeText']} on {disk['path']}; about {human(needed_bytes(apps))} is needed")
    try:
        memory = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1)) * 1024
        add("ok" if memory >= 3.5e9 else "warning", "Memory",
            human(memory) + ("" if memory >= 3.5e9 else ": installing will be slow, and some AUR apps may fail to build"))
    except (OSError, AttributeError):
        pass
    if downloading():
        if online():
            add("ok", "Internet", "Connected: KalOS will be downloaded (about 2 GB)")
        else:
            add("warning", "No internet connection", "This ISO downloads KalOS, so it cannot install without one.")
    elif catalog.downloads(apps):
        if online():
            add("ok", "Internet", "Connected, for the apps to download")
        else:
            add("warning", "No internet connection",
                "The apps you chose cannot be downloaded. KalOS will install without them.")
    for battery in Path("/sys/class/power_supply").glob("BAT*"):
        try:
            status, level = (battery / "status").read_text().strip(), int((battery / "capacity").read_text())
        except (OSError, ValueError):
            continue
        if status == "Discharging":
            add("warning" if level < 50 else "ok", "Power", f"On battery, {level}%. Plug in the charger to be safe.")
    return found


def explain(error):
    """(title, what to do) for something that went wrong, in plain words."""
    text = error.lower()
    for words, title, advice in (
            (("no space left", "not enough storage", "disk quota"), "Not enough storage",
             "The disk filled up. Choose a bigger disk, or untick some apps."),
            (("input/output error", "i/o error", "read-only file system", "bad block"), "The disk has a fault",
             "The disk reported errors while being written. Try another disk."),
            (("did not appear", "device or resource busy", "in use", "wipefs", "sgdisk", "mkfs", "mount failed"),
             "The disk could not be prepared", "Something else may be using it. Close other disk tools, restart and try again."),
            (("could not resolve", "failed to retrieve", "connection", "network"), "The internet connection failed",
             "Check the connection and try again, or untick the apps that have to be downloaded."),
            (("copying the system failed",), "KalOS could not be copied",
             "The USB stick or disc may be damaged. Write it again, or check the disk."),
            (("bootctl", "grub", "bootable", "file system's id"), "The disk could not be made bootable",
             "Check that the computer starts in the same mode (UEFI or BIOS) as you installed from."),
            (("permission",), "Permission was not given", "Nothing was changed. Start again and choose Allow."),
    ):
        if any(w in text for w in words):
            return title, advice
    return "Installation did not finish", "The details below say what happened."


def problems(choices):
    """What is wrong with the choices, as sentences. Empty when they can be installed."""
    wrong = []
    disk = next((d for d in disks() if d["path"] == choices.get("disk")), None)
    if downloading() and not version():
        wrong.append("This installer does not say which KalOS version it is.")
    if not disk:
        wrong.append("Choose a disk to install to.")
    elif disk["problem"]:
        wrong.append(f"{disk['path']}: {disk['problem']}.")
    elif disk["size"] < needed_bytes([a for a in choices.get("apps") or [] if a in catalog.APPS]):
        wrong.append(f"Not enough storage: these choices need about {human(needed_bytes(choices['apps']))}, "
                     f"and {disk['path']} has {disk['sizeText']}.")
    if choices.get("filesystem") not in FILESYSTEMS:
        wrong.append("Choose a file system.")
    name = choices.get("username", "")
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name):
        wrong.append("User name: lower-case letters, digits, - and _, starting with a letter.")
    elif name in ("root", "liveuser", "sddm", "bin", "daemon", "mail", "ftp", "http", "nobody", "dbus", "polkitd"):
        wrong.append(f"The user name “{name}” is reserved.")
    full = choices.get("fullname", "")
    if any(c in full for c in ":,\n\r") or len(full) > 80:
        wrong.append("Your name cannot contain : or , or line breaks.")
    if "\n" in choices.get("password", "") or "\r" in choices.get("password", ""):
        wrong.append("A password cannot contain line breaks.")
    if not re.fullmatch(r"[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", choices.get("hostname", "")):
        wrong.append("Computer name: letters, digits and hyphens.")
    if choices.get("timezone") not in time_zones():
        wrong.append("Unknown time zone.")
    if choices.get("locale") not in locales():
        wrong.append("Unknown language.")
    if choices.get("keyboard") not in KEYBOARDS:
        wrong.append("Unknown keyboard layout.")
    apps = choices.get("apps")
    if not isinstance(apps, list) or any(a not in catalog.APPS for a in apps):
        wrong.append("Unknown app in the list.")
    return wrong


def online():
    """Can the package archive be reached? Only needed for apps that are not on the image."""
    try:
        import urllib.request
        server = next(line.split("=", 1)[1].strip() for line in Path("/etc/pacman.d/mirrorlist").read_text().splitlines()
                      if line.strip().startswith("Server"))
        url = server.replace("$repo", "core").replace("$arch", "x86_64") + "/core.db"
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "kalos-installer"}), timeout=15)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- doing it

class Installer:
    def __init__(self, choices, dry_run=False):
        self.c = dict(DEFAULTS, **choices)
        self.dry = dry_run
        self.uefi = firmware() == "uefi" or (TEST and os.environ.get("KALOS_INSTALL_UEFI") == "1")
        disk = self.c["disk"]
        join = "p" if disk and disk[-1].isdigit() else ""
        self.boot_part = f"{disk}{join}1"  # EFI system partition, or the BIOS boot partition
        self.root_part = f"{disk}{join}2"
        self.log = None

    def say(self, percent, message):
        print(f"@@{percent} {message}", flush=True)
        self.note(f"== {message}")

    def note(self, text):
        if self.log:
            self.log.write(text + "\n")
            self.log.flush()

    def run(self, *command, text=None, check=True, secret=False):
        self.note("$ " + " ".join(command))
        if self.dry:
            print("   would run:", " ".join(command), flush=True)
            return ""
        done = subprocess.run(command, input=text, capture_output=True, text=True)
        if not secret:
            self.note((done.stdout + done.stderr).strip())
        if check and done.returncode:
            raise InstallError(f"{command[0]} failed: {(done.stderr.strip().splitlines() or ['no message'])[-1]}")
        return done.stdout.strip()

    def chroot(self, *command, **options):
        return self.run("arch-chroot", str(TARGET), *command, **options)

    def write(self, path, text, mode=None):
        self.note(f"write {path}")
        if self.dry:
            print("   would write:", path, flush=True)
            return
        file = TARGET / path
        file.parent.mkdir(parents=True, exist_ok=True)
        if file.is_symlink():
            file.unlink()
        file.write_text(text)
        if mode is not None:
            file.chmod(mode)

    def remove(self, *patterns):
        for pattern in patterns:
            self.note(f"remove {pattern}")
            if self.dry:
                print("   would remove:", pattern, flush=True)
                continue
            for path in list(TARGET.glob(pattern)):
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
                else:
                    path.unlink(missing_ok=True)

    # ---- steps

    def partition(self):
        disk = self.c["disk"]
        self.say(2, f"Erasing {disk}")
        self.run("wipefs", "-a", disk)
        self.run("sgdisk", "--zap-all", disk)
        first = ["-n", "1:0:+1G", "-t", "1:ef00"] if self.uefi else ["-n", "1:0:+1M", "-t", "1:ef02"]
        self.run("sgdisk", *first, "-n", "2:0:0", "-t", "2:8300", "-c", "2:KalOS", disk)
        self.run("partprobe", disk, check=False)
        self.run("udevadm", "settle", check=False)
        if not self.dry and not Path(self.root_part).exists():
            raise InstallError("The new partitions did not appear.")

    def format(self):
        self.say(5, "Formatting")
        if self.uefi:
            self.run("mkfs.fat", "-F", "32", "-n", "KALOSEFI", self.boot_part)
        if self.c["filesystem"] == "ext4":
            self.run("mkfs.ext4", "-F", "-L", "KalOS", self.root_part)
        else:
            self.run("mkfs.btrfs", "-f", "-L", "KalOS", self.root_part)

    def mount(self):
        self.say(8, "Mounting")
        if not self.dry:
            TARGET.mkdir(parents=True, exist_ok=True)
        if self.c["filesystem"] == "btrfs":
            self.run("mount", self.root_part, str(TARGET))
            for volume in ("@", "@home"):
                self.run("btrfs", "subvolume", "create", str(TARGET / volume))
            self.run("umount", str(TARGET))
            self.run("mount", "-o", "subvol=@,compress=zstd", self.root_part, str(TARGET))
            self.run("mount", "--mkdir", "-o", "subvol=@home,compress=zstd", self.root_part, str(TARGET / "home"))
        else:
            self.run("mount", self.root_part, str(TARGET))
        if self.uefi:
            self.run("mount", "--mkdir", "-o", "umask=0077", self.boot_part, str(TARGET / "boot"))

    def copy(self):
        self.say(10, "Copying KalOS to the disk")
        command = ["rsync", "-aHAXx", "--info=progress2", "--no-inc-recursive", f"{SOURCE}/", f"{TARGET}/"]
        self.note("$ " + " ".join(command))
        if self.dry:
            print("   would run:", " ".join(command), flush=True)
            return
        with LOG.with_suffix(".rsync").open("w") as errors:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, text=True)
            shown = 10
            for line in process.stdout:  # universal newlines also splits rsync's \r updates
                found = re.search(r"(\d+)%", line)
                if found:
                    percent = 10 + int(found.group(1)) * 65 // 100
                    if percent > shown:
                        shown = percent
                        print(f"@@{percent} Copying KalOS to the disk", flush=True)
            if process.wait():
                raise InstallError("Copying the system failed.")

    def fetch(self):
        """The installer ISO: build the system from downloaded packages."""
        self.say(10, "Downloading KalOS")
        packages = [line for line in PACKAGE_LIST.read_text().split() if line]
        conf = Path("/run/kalos-pacman.conf")
        text = ("[options]\nArchitecture = auto\nSigLevel = Required DatabaseOptional\n"
                "LocalFileSigLevel = Optional\nParallelDownloads = 3\n"
                "[core]\nInclude = /etc/pacman.d/mirrorlist\n[extra]\nInclude = /etc/pacman.d/mirrorlist\n"
                f"[kalos]\nSigLevel = Optional TrustAll\nServer = {kalos_server()}\n")
        if not self.dry:
            conf.write_text(text)
        # Arch first, then KalOS's own files, which may replace files that Arch's packages put there
        self.pacstrap(["-C", str(conf), "-K", str(TARGET), *packages], 10, 72)
        self.say(73, "Adding KalOS")
        self.pacstrap(["-C", str(conf), str(TARGET), "kalos-system", "yay-bin", "--overwrite=*"], 73, 75)

        # what build.sh does to the images that are copied
        for name in ("etc/os-release", "etc/pacman.d/mirrorlist"):
            self.write(name, Path("/", name).read_text() if not self.dry else "")
        self.run("systemctl", f"--root={TARGET}", "enable", "sddm.service", "NetworkManager.service",
                 "bluetooth.service", "cups.socket", "systemd-timesyncd.service")
        # for virtual machines; each only starts inside its own kind
        self.run("systemctl", f"--root={TARGET}", "enable", "vboxservice.service", "vmtoolsd.service", check=False)
        self.remove("var/cache/pacman/pkg/*")

    def pacstrap(self, arguments, start, end, tries=4):
        """pacstrap with progress. The archive can stall, and what already arrived is kept."""
        command = ["pacstrap", *arguments]
        self.note("$ " + " ".join(command))
        if self.dry:
            print("   would run:", " ".join(command[:6]), "...", flush=True)
            return
        last = ""
        for attempt in range(tries):
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                       errors="replace", env=dict(os.environ, LC_ALL="C.UTF-8"))
            total = fetched = installed = 0
            shown = start
            for line in process.stdout:
                self.note(line.rstrip())
                found = re.match(r"Packages \((\d+)\)", line)
                if found:
                    total = int(found.group(1))
                elif line.rstrip().endswith("downloading..."):
                    fetched += 1
                elif re.match(r"(installing|reinstalling|upgrading) \S+\.\.\.", line):
                    installed += 1
                else:
                    if line.startswith("error:"):
                        last = line.strip()
                    continue
                if total:  # downloading is the larger part of the time
                    done = 0.65 * min(1, installed / total if installed else fetched / total) if not installed \
                        else 0.65 + 0.35 * min(1, installed / total)
                    percent = start + int((end - start) * done)
                    if percent > shown:
                        shown = percent
                        what = "Installing KalOS" if installed else "Downloading KalOS"
                        print(f"@@{percent} {what} ({installed or fetched} of {total})", flush=True)
            if not process.wait():
                return
            self.note(f"pacstrap attempt {attempt + 1} failed")
        raise InstallError(f"Downloading failed: {last or 'check the internet connection'}")

    def clean(self):
        """Take out what only belongs on a live system (or would be a hole on an installed one)."""
        self.say(76, "Removing live-system settings")
        system = "etc/systemd/system"
        self.remove(
            # automatic logins, the live account, passwordless sudo, root SSH access
            "etc/sddm.conf.d/10-live.conf", "etc/sysusers.d/liveuser.conf", "etc/tmpfiles.d/liveuser.conf",
            "etc/sudoers.d/10-wheel", f"{system}/getty@tty1.service.d", "root/.ssh", "root/.automated_script.sh",
            "root/.zlogin", "root/.gnupg", "etc/ssh/sshd_config.d/10-archiso.conf", "etc/ssh/ssh_host_*",
            f"{system}/multi-user.target.wants/sshd.service",
            # live boot and live-only services
            "etc/mkinitcpio.conf.d/archiso.conf", f"{system}/choose-mirror.service", f"{system}/livecd-*",
            f"{system}/*/livecd-*", f"{system}/*/choose-mirror.service", f"{system}/pacman-init.service",
            f"{system}/*/pacman-init.service", f"{system}/etc-pacman.d-gnupg.mount", f"{system}/cloud-init.target.wants",
            f"{system}/*/systemd-time-wait-sync.service", "etc/systemd/journald.conf.d/volatile-storage.conf",
            "etc/systemd/logind.conf.d/do-not-suspend.conf",
            # the installer itself, and what makes an ISO start it instead of the desktop
            "etc/kalos-installer-only", "usr/lib/systemd/system/kalos-installer.service",
            f"{system}/sddm.service.d/installer.conf",
            f"{system}/multi-user.target.wants/kalos-installer.service", "usr/share/kalos/repo",
            "etc/skel/Desktop/org.kalos.install.desktop", "etc/skel/.config/autostart/org.kalos.welcome.desktop",
            "usr/share/applications/org.kalos.install.desktop", "usr/lib/kalos/install",
        )
        self.write("etc/sudoers.d/10-wheel", "%wheel ALL=(ALL:ALL) ALL\n", 0o440)
        self.write("etc/machine-id", "")

    def configure(self):
        c = self.c
        self.say(78, "Writing your settings")
        if not self.dry:
            fstab = subprocess.run(["genfstab", "-U", str(TARGET)], capture_output=True, text=True, check=True).stdout
            self.write("etc/fstab", fstab)
        self.write("etc/hostname", c["hostname"] + "\n")
        self.write("etc/hosts", f"127.0.0.1 localhost\n::1 localhost\n127.0.1.1 {c['hostname']}\n")
        self.write("etc/locale.gen", "".join(f"{name} UTF-8\n" for name in sorted({c["locale"], "en_US.UTF-8"})))
        self.write("etc/locale.conf", f"LANG={c['locale']}\n")
        self.write("etc/vconsole.conf", f"KEYMAP={KEYBOARDS[c['keyboard']][1]}\n")
        self.write("etc/X11/xorg.conf.d/00-keyboard.conf",
                   'Section "InputClass"\n    Identifier "system-keyboard"\n    MatchIsKeyboard "on"\n'
                   f'    Option "XkbLayout" "{c["keyboard"]}"\nEndSection\n')
        self.write("etc/skel/.config/kxkbrc", f"[Layout]\nLayoutList={c['keyboard']}\nUse=true\n")
        self.chroot("ln", "-sf", f"/usr/share/zoneinfo/{c['timezone']}", "/etc/localtime")
        self.chroot("hwclock", "--systohc", check=False)
        self.chroot("locale-gen")

    def account(self):
        c = self.c
        self.say(82, "Creating your account")
        self.chroot("useradd", "-m", "-G", "wheel,audio,video", "-c", c["fullname"] or c["username"],
                    "-s", "/bin/bash", "--", c["username"])
        if c["password"]:
            self.chroot("chpasswd", text=f"{c['username']}:{c['password']}\n", secret=True)
        else:
            self.chroot("passwd", "-d", c["username"])
        self.chroot("passwd", "-l", "root")  # administration goes through your account
        if c["autologin"]:
            self.write("etc/sddm.conf.d/10-installed.conf", f"[Autologin]\nUser={c['username']}\nSession=kalos\n")
        else:
            # "Switch User" only misbehaves with an automatic login (see etc/xdg/kdeglobals)
            self.remove("etc/xdg/kdeglobals")

    def boot_setup(self):
        self.say(84, "Preparing the kernel")
        source = TARGET if downloading() else SOURCE
        kernels = sorted(source.glob("usr/lib/modules/*/vmlinuz"))
        if not self.dry and not kernels:
            raise InstallError("No kernel found in the system image.")
        kernel = kernels[-1].relative_to(source) if kernels else Path("usr/lib/modules/VERSION/vmlinuz")
        self.run("cp", str(TARGET / kernel), str(TARGET / "boot/vmlinuz-linux"))
        self.write("etc/mkinitcpio.d/linux.preset",
                   'ALL_kver="/boot/vmlinuz-linux"\nPRESETS=(\'default\' \'fallback\')\n'
                   'default_image="/boot/initramfs-linux.img"\n'
                   'fallback_image="/boot/initramfs-linux-fallback.img"\nfallback_options="-S autodetect"\n')
        self.chroot("mkinitcpio", "-P")
        self.say(92, "Setting up the package keyring")
        self.chroot("pacman-key", "--init")
        self.chroot("pacman-key", "--populate", "archlinux")
        self.chroot("pacman", "-Rn", "--noconfirm", "mkinitcpio-archiso", check=False)
        if not downloading():  # the offline ISO carried it for the installer only
            self.chroot("pacman", "-Rns", "--noconfirm", "cage", check=False)

    def warn(self, message):
        print(f"!! {message}", flush=True)
        self.note(f"WARNING: {message}")

    def apps(self):
        """Remove the included apps that were not wanted, then add the others."""
        chosen = self.c["apps"]
        add, remove = catalog.plan(chosen)
        if remove:
            self.say(93, "Removing apps you did not choose")
            self.chroot("pacman", "-Rns", "--noconfirm", *remove, check=False)
        added, failed = [], []
        packaged = add["repo"] + add["multilib"]
        if add["multilib"]:
            self.chroot("sed", "-i", r"/^#\[multilib\]/,/^#Include/ s/^#//", "/etc/pacman.conf")
        if packaged:
            self.say(94, f"Downloading {len(packaged)} app(s). This can take a long while")
            if self.download("pacman", "-Sy", "--noconfirm", "--needed", *packaged):
                added += packaged
            else:
                failed += packaged
        if add["aur"]:
            added += self.from_aur(add["aur"], failed)
        if failed:
            names = ", ".join(catalog.APPS[p]["name"] for p in failed)
            self.warn(f"These could not be installed: {names}. Try later with: yay -S {' '.join(failed)}")
        self.defaults([p for p in chosen if catalog.APPS[p]["included"] or p in added])

    def download(self, *command, tries=3):
        """The package archive is slow and sometimes stalls, so try a few times."""
        for attempt in range(tries):
            try:
                self.chroot(*command)
                return True
            except InstallError as error:
                self.note(f"attempt {attempt + 1} failed: {error}")
        return False

    def from_aur(self, packages, failed):
        """yay refuses to run as root, so it runs as the new user, who may use pacman without a
        password only until this step ends."""
        user = self.c["username"]
        rule = "etc/sudoers.d/99-kalos-install"
        added = []
        self.write(rule, f"{user} ALL=(root) NOPASSWD: /usr/bin/pacman\n", 0o440)
        try:
            if not self.download("pacman", "-Sy", "--noconfirm", "--needed", "base-devel", "git"):
                failed += packages
                return added
            for number, package in enumerate(packages, 1):
                self.say(95, f"Building {catalog.APPS[package]['name']} from the AUR ({number} of {len(packages)})")
                if self.download("runuser", "-u", user, "--", "env", f"HOME=/home/{user}", f"USER={user}",
                                 "yay", "-S", "--noconfirm", "--needed", "--removemake", "--cleanafter",
                                 "--answerclean", "None", "--answerdiff", "None", package, tries=2):
                    added.append(package)
                else:
                    failed.append(package)
        finally:
            self.remove(rule)
        return added

    def defaults(self, present):
        """Open files with the chosen apps, and put them where the removed ones were."""
        lines = ["[Default Applications]", "inode/directory=org.kalos.files.desktop"]
        done = set()
        for package in catalog.APPS:  # catalog order: the first chosen app of a kind wins
            if package in present:
                for mime in catalog.MIMES.get(package, []):
                    if mime not in done:
                        done.add(mime)
                        lines.append(f"{mime}={catalog.APPS[package]['desktop']}")
        self.write("etc/xdg/mimeapps.list", "\n".join(lines) + "\n")

        swaps = {"firefox.desktop": catalog.first(present, "browser"), "org.kde.kate.desktop": catalog.first(present, "editor")}
        for path in ("usr/share/plasma/shells/org.kde.plasma.desktop/contents/updates/kalos-panel.js",
                     "usr/share/plasma/plasmoids/org.kalos.launcher/contents/config/main.xml"):
            file = TARGET / path
            if self.dry or not file.is_file():
                continue
            text = file.read_text()
            for old, package in swaps.items():
                new = catalog.APPS[package]["desktop"] if package else None
                if new:
                    text = text.replace(old, new)
                else:  # nothing of that kind: drop the entry from the lists
                    text = re.sub(rf'\s*"(applications:)?{re.escape(old)}",?', "", text)
                    text = text.replace(f",{old}", "").replace(f"{old},", "")
            file.write_text(text)

    def bootloader(self):
        self.say(96, "Making the disk bootable")
        uuid = "UUID" if self.dry else output("blkid", "-s", "UUID", "-o", "value", self.root_part)
        if not uuid:
            raise InstallError("Could not read the new file system's ID.")
        flags = " rootflags=subvol=@" if self.c["filesystem"] == "btrfs" else ""
        if self.uefi:
            self.chroot("bootctl", "--esp-path=/boot", *(["--no-variables"] if TEST else []), "install")
            self.write("boot/loader/loader.conf",
                       f"default {'kalos-fallback' if TEST else 'kalos'}.conf\ntimeout 2\neditor no\n")
            for name, title, image in (("kalos", "KalOS", "initramfs-linux.img"),
                                       ("kalos-fallback", "KalOS (safe start)", "initramfs-linux-fallback.img")):
                self.write(f"boot/loader/entries/{name}.conf",
                           f"title {title}\nlinux /vmlinuz-linux\ninitrd /{image}\n"
                           f"options root=UUID={uuid} rw{flags} quiet\n")
        else:
            self.chroot("sed", "-i", "s/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR=\"KalOS\"/;"
                        "s/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=2/", "/etc/default/grub")
            self.chroot("grub-install", "--target=i386-pc", self.c["disk"])
            self.chroot("grub-mkconfig", "-o", "/boot/grub/grub.cfg")

    def unmount(self):
        self.run("sync", check=False)
        self.run("umount", "-R", str(TARGET), check=False)

    def install(self):
        if not self.dry:
            self.log = LOG.open("w")
            LOG.chmod(0o600)
        try:
            self.partition()
            self.format()
            self.mount()
            if downloading():
                self.fetch()
            else:
                self.copy()
            self.clean()
            self.configure()
            self.account()
            self.boot_setup()
            self.apps()
            self.bootloader()
            self.say(99, "Finishing")
        finally:
            self.unmount()
        self.say(100, "KalOS is installed")


def main():
    if sys.argv[1:2] == ["disks"]:
        print(json.dumps(disks()))
        return 0
    if sys.argv[1:2] != ["install"]:
        print(__doc__)
        return 2
    dry = "--dry-run" in sys.argv[2:]
    try:
        choices = dict(DEFAULTS, **json.loads(sys.stdin.read()))
    except (ValueError, TypeError):
        print("The choices were not readable.", file=sys.stderr)
        return 2
    wrong = problems(choices)
    if not dry:
        if os.geteuid() != 0:
            wrong.append("Installing needs administrator rights.")
        if not SOURCE.is_dir() or not (LIVE_MEDIUM.is_dir() or TEST):
            wrong.append("KalOS can only be installed from its live system.")
    if wrong:
        print("\n".join(wrong), file=sys.stderr)
        return 2
    try:
        Installer(choices, dry).install()
    except (InstallError, OSError, subprocess.SubprocessError) as error:
        try:  # the last of the log, for the "Details" box (it never holds the password)
            for line in LOG.read_text(errors="replace").splitlines()[-30:]:
                print(f"!L {line}", flush=True)
        except OSError:
            pass
        print(f"Installation failed: {error}\nDetails are in {LOG}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
