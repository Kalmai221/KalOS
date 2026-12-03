"""Version information shown by KalOS apps."""
import platform

from PySide6.QtCore import qVersion


def versions():
    """Rows for an About page. The OS values are written into os-release by the build."""
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    rows = [
        ("KalOS version", release.get("VERSION_ID")),
        ("Image built", release.get("IMAGE_VERSION", "").replace(".", "-")),
        ("Package snapshot", release.get("BUILD_ID", "").removeprefix("snapshot-")),
        ("Linux kernel", platform.release()),
        ("Qt", qVersion()),
    ]
    return [{"name": name, "value": value or "Unknown"} for name, value in rows]
