"""Draws a picture of an SDDM theme, for "View login screen" in KalOS Settings.

The theme gets stand-in versions of what SDDM would give it (real account names, but nothing can
sign in, shut down or restart), is drawn off screen and saved.

usage: preview.py THEME OUTPUT.png
"""
import os
import pwd
import sys
from configparser import ConfigParser
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"

from PySide6.QtCore import Property, QByteArray, QObject, Qt, QTimer, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QStandardItem, QStandardItemModel  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402

USER_ROLES = ["name", "realName", "homeDir", "icon", "needsPassword"]
SESSION_DIR = Path("/usr/share/kalos/wayland-sessions")


class Model(QStandardItemModel):
    def __init__(self, rows, roles, last=0):
        super().__init__()
        self.names = {Qt.UserRole + i + 1: QByteArray(r.encode()) for i, r in enumerate(roles)}
        self._last = last
        for row in rows:
            item = QStandardItem()
            for i, value in enumerate(row):
                item.setData(value, Qt.UserRole + i + 1)
            self.appendRow(item)

    def roleNames(self):
        return self.names

    lastIndex = Property(int, lambda self: self._last, constant=True)
    lastUser = Property(str, lambda self: "", constant=True)
    count = Property(int, lambda self: self.rowCount(), constant=True)


class Sddm(QObject):
    """Looks like SDDM's object; does nothing."""
    loginFailed = Signal()
    loginSucceeded = Signal()
    informationMessage = Signal(str)
    canReboot = Property(bool, lambda self: True, constant=True)
    canPowerOff = Property(bool, lambda self: True, constant=True)
    canSuspend = Property(bool, lambda self: False, constant=True)
    canHibernate = Property(bool, lambda self: False, constant=True)
    canHybridSleep = Property(bool, lambda self: False, constant=True)
    hostName = Property(str, lambda self: os.uname().nodename, constant=True)

    @Slot(str, str, int)
    def login(self, user, password, session):
        pass


class Keyboard(QObject):
    capsLock = Property(bool, lambda self: False, constant=True)
    numLock = Property(bool, lambda self: False, constant=True)
    currentLayout = Property(int, lambda self: 0, constant=True)
    layouts = Property("QVariantList", lambda self: [{"shortName": "us", "longName": "English (US)"}], constant=True)


def settings(folder):
    parser = ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    parser.read([folder / "theme.conf", folder / "theme.conf.user"], encoding="utf-8")
    return dict(parser["General"]) if parser.has_section("General") else {}


def main():
    theme, output = sys.argv[1], sys.argv[2]
    folder = Path("/usr/share/sddm/themes") / theme
    if "/" in theme or not (folder / "Main.qml").is_file():
        return 1
    app = QGuiApplication(sys.argv[:1])
    users = [[u.pw_name, u.pw_gecos.split(",")[0], u.pw_dir, "", True]
             for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000]
    sessions = [["KalOS"]] if SESSION_DIR.is_dir() else [["Plasma"]]
    objects = {"userModel": Model(users, USER_ROLES), "sessionModel": Model(sessions, ["name"]),
               "sddm": Sddm(), "keyboard": Keyboard()}
    view = QQuickView()
    context = view.rootContext()
    for name, value in objects.items():
        context.setContextProperty(name, value)
    context.setContextProperty("config", settings(folder))
    context.setContextProperty("primaryScreen", True)
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    view.resize(1280, 800)
    view.setSource(QUrl.fromLocalFile(str(folder / "Main.qml")))
    if view.status() != QQuickView.Ready:
        return 1
    view.show()
    QTimer.singleShot(1200, app.quit)
    app.exec()
    return 0 if view.grabWindow().save(output) else 1


if __name__ == "__main__":
    sys.exit(main())
