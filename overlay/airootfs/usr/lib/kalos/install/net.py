"""Finding and joining networks with NetworkManager, for both installers. No Qt."""
import re
import subprocess


def nmcli(*arguments, timeout=45):
    """(worked, output)"""
    try:
        done = subprocess.run(["nmcli", *arguments], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        return False, str(error)
    return done.returncode == 0, done.stdout if done.returncode == 0 else done.stderr


def fields(line):
    """One line of nmcli -t: split at colons, which are escaped inside a value."""
    return [part.replace("\\:", ":").replace("\\\\", "\\") for part in re.split(r"(?<!\\):", line)]


def devices():
    """[{"device", "type": "ethernet"|"wifi", "state", "connection"}]"""
    found = []
    for line in nmcli("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")[1].splitlines():
        parts = fields(line)
        if len(parts) >= 4 and parts[1] in ("ethernet", "wifi"):
            found.append({"device": parts[0], "type": parts[1], "state": parts[2], "connection": parts[3]})
    return found


def wired():
    """Ethernet ports with what to say about each."""
    ports = []
    for port in (d for d in devices() if d["type"] == "ethernet"):
        state = port["state"]
        if state.startswith("connected"):
            text = "Connected"
        elif state.startswith("connecting"):
            text = "Connecting…"
        elif state == "unavailable":
            text = "No cable plugged in"
        else:
            text = "Cable plugged in, not connected"
        ports.append({"device": port["device"], "text": text, "connected": state.startswith("connected"),
                      "ready": state == "disconnected"})
    return ports


def has_wifi():
    return any(d["type"] == "wifi" for d in devices())


def wifi(rescan=False):
    """Networks in range, the one in use first and then the strongest."""
    if rescan:
        nmcli("radio", "wifi", "on")
    worked, output = nmcli("-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list",
                           "--rescan", "yes" if rescan else "auto")
    found = {}
    for line in output.splitlines() if worked else []:
        parts = fields(line)
        if len(parts) < 4 or not parts[3]:
            continue
        entry = {"ssid": parts[3], "signal": int(parts[1] or 0), "secure": parts[2] not in ("", "--"),
                 "active": parts[0] == "*"}
        if entry["ssid"] not in found or entry["active"]:
            found[entry["ssid"]] = entry
    return sorted(found.values(), key=lambda n: (not n["active"], -n["signal"]))


def join(ssid, password="", hidden=False):
    """Why it did not work, or "". The system running an installer has one user, the one at the
    keyboard, so the password in the process list hides nothing from anyone."""
    command = ["--wait", "30", "device", "wifi", "connect", ssid]
    if password:
        command += ["password", password]
    if hidden:
        command += ["hidden", "yes"]
    worked, output = nmcli(*command)
    if worked:
        return ""
    nmcli("connection", "delete", "id", ssid)  # or the wrong password is remembered
    text = output.lower()
    if "secrets" in text or "password" in text or "802-11-wireless-security" in text:
        return "Could not connect. Check the password and try again."
    if "no network with ssid" in text:
        return f"“{ssid}” was not found. Check the name and that it is in range."
    return "Could not connect. Try again, or move closer to the router."


def connect_wired(device):
    worked, _ = nmcli("--wait", "30", "device", "connect", device)
    return "" if worked else "The cable did not connect. Check it and the router."
