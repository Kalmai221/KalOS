"""The KalOS installer in text mode, for the small CLI ISO. It asks the same questions as the graphical
one and hands the answers to engine.py, which does the work. It ERASES THE WHOLE DISK it is given.
"""
import getpass
import json
import subprocess
import sys
from pathlib import Path

import engine
import catalog
import net

ENGINE = str(Path(__file__).with_name("engine.py"))
BOLD, DIM, VIOLET, RED, OFF = "\033[1m", "\033[2m", "\033[35m", "\033[31m", "\033[0m"


def title(text):
    print(f"\n{BOLD}{VIOLET}{text}{OFF}")


def ask(question, default=""):
    answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip()
    return answer or default


def yes(question, default=False):
    answer = input(f"{question} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not answer else answer.startswith("y")


def pick(question, options, labels=None, default=0):
    """One of a short list, by number."""
    labels = labels or options
    for number, label in enumerate(labels, 1):
        print(f"  {number}. {label}")
    while True:
        answer = ask(question, str(default + 1))
        if answer.isdigit() and 0 < int(answer) <= len(options):
            return options[int(answer) - 1]
        print("Type one of the numbers.")


def search(question, items, default):
    """One of a long list: type part of the name."""
    while True:
        answer = ask(f"{question} (type part of it)", default).replace(" ", "_")
        if answer in items:
            return answer
        found = [i for i in items if answer.lower() in i.lower()]
        if len(found) == 1:
            return found[0]
        if not found:
            print("Nothing matches.")
        elif len(found) <= 20:
            return pick("Which one", found)
        else:
            print(f"{len(found)} match; type more of it. For example: {', '.join(found[:5])}")


def network():
    """Find and join Ethernet or Wi-Fi; goes on only once the internet can be reached."""
    rescan = True
    while True:
        title("Network")
        online = engine.online()
        print("Connected to the internet." if online else
              f"{RED}Not connected.{OFF} KalOS is downloaded while installing, so connect first.")
        choices = []  # (label, what to do)
        ports = net.wired()
        for port in ports:
            print(f"  Ethernet {port['device']}: {port['text']}")
            if port["ready"]:
                choices.append((f"Connect Ethernet {port['device']}", ("wired", port["device"])))
        if net.has_wifi():
            print("  Searching for Wi-Fi…" if rescan else "", end="\r")
            for found in net.wifi(rescan)[:15]:
                mark = "connected" if found["active"] else "password" if found["secure"] else "open"
                choices.append((f"Wi-Fi  {found['ssid'][:32]:<32} {found['signal']:>3}%  {mark}", ("wifi", found)))
            choices.append(("Join a hidden Wi-Fi network", ("hidden", None)))
        else:
            print("  No Wi-Fi adapter found.")
        choices.append(("Search again", ("again", None)))
        choices.append(("Shut down", ("off", None)))
        if online:
            choices.insert(0, ("Continue", ("go", None)))
        print()
        what, value = pick("Choose", [c[1] for c in choices], [c[0] for c in choices])
        rescan = what == "again"
        problem = ""
        if what == "go":
            return
        if what == "off":
            subprocess.run(["systemctl", "poweroff"])
            sys.exit(0)
        if what == "wired":
            problem = net.connect_wired(value)
        elif what == "wifi" and not value["active"]:
            password = getpass.getpass(f"Password for {value['ssid']}: ") if value["secure"] else ""
            print("Connecting…")
            problem = net.join(value["ssid"], password)
        elif what == "hidden":
            name = ask("Network name")
            if name:
                password = getpass.getpass("Password (empty if open): ")
                print("Connecting…")
                problem = net.join(name, password, hidden=True)
        if problem:
            print(f"{RED}{problem}{OFF}")
            input("Press Enter.")


def disk(choices):
    title("Disk")
    while True:
        disks = engine.disks()
        usable = [d for d in disks if not d["problem"]]
        for d in disks:
            if d["problem"]:
                print(f"{DIM}  {d['path']}  {d['sizeText']}  {d['model']}: {d['problem']}{OFF}")
        if usable:
            break
        input("No disk can be used. Connect one and press Enter.")
    choices["disk"] = pick("Disk to ERASE and install to", [d["path"] for d in usable],
                           [f"{d['path']}  {d['sizeText']}  {d['model']}" for d in usable])
    choices["filesystem"] = pick("File system", list(engine.FILESYSTEMS))


def account(choices):
    title("Your account")
    choices["fullname"] = ask("Your name")
    first = "".join(c for c in choices["fullname"].lower().split(" ")[0] if c.isascii() and c.isalnum())
    choices["username"] = ask("User name", first if first[:1].isalpha() else "")
    while True:
        password = getpass.getpass("Password (empty for none): ")
        if not password:
            if yes("Anyone at the computer can then use it. Have no password"):
                break
        elif password == getpass.getpass("The same again: "):
            break
        else:
            print("The two are not the same.")
    choices["password"] = password
    choices["autologin"] = yes("Sign in automatically", not password)
    choices["hostname"] = ask("Computer name", engine.DEFAULTS["hostname"])


def region(choices):
    title("Region")
    choices["timezone"] = search("Time zone", engine.time_zones(), engine.DEFAULTS["timezone"])
    choices["locale"] = search("Language", engine.locales(), engine.DEFAULTS["locale"])
    keys = list(engine.KEYBOARDS)
    choices["keyboard"] = pick("Keyboard", keys, [engine.KEYBOARDS[k][0] for k in keys])


def apps(choices):
    title("Apps")
    ids = [a[0] for _, _, group in catalog.CATEGORIES for a in group]
    chosen = set(choices["apps"])
    while True:
        number = 0
        for _, name, group in catalog.CATEGORIES:
            print(f"{BOLD}{name}{OFF}")
            cells = []
            for entry in group:
                number += 1
                cells.append(f"{number:>3} [{'x' if entry[0] in chosen else ' '}] {entry[1]:<24}")
            for at in range(0, len(cells), 2):
                print("".join(cells[at:at + 2]))
        answer = input("Numbers to tick or untick, or Enter to go on: ").replace(",", " ").split()
        if not answer:
            break
        for word in answer:
            if word.isdigit() and 0 < int(word) <= len(ids):
                chosen ^= {ids[int(word) - 1]}
    choices["apps"] = [i for i in ids if i in chosen]


def install(choices):
    title("Installing")
    process = subprocess.Popen([sys.executable, ENGINE, "install"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True)
    process.stdin.write(json.dumps(choices))  # the password stays off the command line
    process.stdin.close()
    for line in process.stdout:
        line = line.rstrip()
        if line.startswith("@@"):
            percent, _, message = line[2:].partition(" ")
            filled = int(percent) * 30 // 100
            print(f"\r\033[K[{'#' * filled}{'-' * (30 - filled)}] {percent:>3}%  {message}", end="", flush=True)
        elif line.startswith(("!! ", "!L ")):
            print(f"\n{line[3:]}", end="")
    print()
    return process.wait() == 0


def main():
    print(f"\033[2J\033[H{BOLD}{VIOLET}KalOS {engine.version()} installer{OFF}\n"
          "Nothing on this computer changes until you confirm. Ctrl+C starts over.")
    if engine.downloading():
        network()
    choices = dict(engine.DEFAULTS)
    disk(choices)
    while True:
        account(choices)
        region(choices)
        apps(choices)
        wrong = engine.problems(choices)
        if not wrong:
            break
        title("Please correct")
        print("\n".join(wrong))
        if any(w.startswith(("Choose a disk", "/dev/", "Not enough storage")) for w in wrong):
            disk(choices)
    title("Check")
    for item in engine.checks(choices):
        print(f"{RED if item['level'] == 'warning' else ''}  {item['title']}: {item['text']}{OFF}")
    print(f"\n{RED}Everything on {choices['disk']} will be erased, including other systems and files.{OFF}")
    if input("Type ERASE to install: ").strip() != "ERASE":
        print("Nothing was changed.")
        input("Press Enter to start over.")
        return 1
    if install(choices):
        input("KalOS is installed. Remove the USB stick or disc, then press Enter to restart.")
        subprocess.run(["systemctl", "reboot"])
        return 0
    input("It did not finish (see /var/log/kalos-install.log). Press Enter to start over.")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(1)  # the service starts it again
