"""KalOS installer, graphical. The design is in Installer.qml, the work in engine.py (run as root
through pkexec, so the KalOS window asks for permission first).

usage: gui.py            open on the "Try or install" screen
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

import engine
import catalog

ENGINE = str(Path(__file__).with_name("engine.py"))


class Install(QObject):
    changed = Signal()
    disksChanged = Signal()

    def __init__(self):
        super().__init__()
        self._disks = engine.disks()
        self._percent = 0
        self._status = ""
        self._state = ""  # "", "working", "done" or "failed"
        self._errors = ""
        self._warnings = ""
        self._details = []
        self._title = ""
        self._advice = ""
        self._checks = []
        self._started = 0.0
        self._online = True
        self._buffer = ""
        self._process = None

    disks = Property("QVariantList", lambda self: self._disks, notify=disksChanged)
    zones = Property("QStringList", lambda self: engine.time_zones(), constant=True)
    languages = Property("QStringList", lambda self: engine.locales(), constant=True)
    keyboards = Property("QVariantList", lambda self: [{"id": k, "name": n} for k, (n, _) in engine.KEYBOARDS.items()],
                         constant=True)
    live = Property(bool, lambda self: engine.LIVE_MEDIUM.is_dir(), constant=True)
    defaults = Property("QVariantMap", lambda self: engine.DEFAULTS, constant=True)
    percent = Property(int, lambda self: self._percent, notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    errors = Property(str, lambda self: self._errors, notify=changed)
    warnings = Property(str, lambda self: self._warnings, notify=changed)
    details = Property(str, lambda self: "\n".join(self._details), notify=changed)
    failTitle = Property(str, lambda self: self._title, notify=changed)
    failAdvice = Property(str, lambda self: self._advice, notify=changed)
    checkList = Property("QVariantList", lambda self: self._checks, notify=changed)

    @Slot(result=int)
    def elapsed(self):
        return int(time.monotonic() - self._started) if self._started else 0

    @Slot("QVariantMap")
    def check(self, choices):
        self._checks = []
        self.changed.emit()

        def work(copy):
            self._checks = engine.checks(copy)
            self.changed.emit()

        threading.Thread(target=work, args=(dict(choices),), daemon=True).start()

    @Slot("QVariantMap", result=str)
    def storageProblem(self, choices):
        return next((p for p in engine.problems(dict(choices)) if p.startswith("Not enough storage")), "")
    online = Property(bool, lambda self: self._online, notify=changed)
    catalogue = Property("QVariantList", lambda self: [
        {"title": title, "apps": [catalog.APPS[a[0]] for a in apps]} for _, title, apps in catalog.CATEGORIES], constant=True)

    @Slot()
    def checkOnline(self):
        def check():
            self._online = engine.online()
            self.changed.emit()
        threading.Thread(target=check, daemon=True).start()

    @Slot()
    def rescan(self):
        found = engine.disks()
        if found != self._disks:
            self._disks = found
            self.disksChanged.emit()

    @Slot("QVariantMap", result=str)
    def problems(self, choices):
        return "\n".join(engine.problems(dict(choices)))

    @Slot("QVariantMap")
    def start(self, choices):
        if self._state == "working":
            return
        self._state, self._percent, self._status, self._errors, self._buffer = "working", 0, "Waiting for permission", "", ""
        self._warnings = ""
        self._details, self._title, self._advice = [], "", ""
        self._started = time.monotonic()
        self.changed.emit()
        process = QProcess(self)
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._finished)
        process.start("pkexec", ["/usr/bin/python", ENGINE, "install"])
        process.write(json.dumps(dict(choices)).encode())  # the password stays off the command line
        process.closeWriteChannel()
        self._process = process

    def _read(self):
        self._buffer += bytes(self._process.readAllStandardOutput()).decode(errors="replace")
        *lines, self._buffer = self._buffer.split("\n")
        for line in lines:
            if line.startswith("@@"):
                percent, _, message = line[2:].partition(" ")
                self._percent, self._status = int(percent), message
            elif line.startswith("!L "):
                self._details.append(line[3:])
            elif line.startswith("!! "):
                self._warnings = (self._warnings + "\n" + line[3:]).strip()
        self.changed.emit()

    def _finished(self, code, _status):
        self._read()
        error = bytes(self._process.readAllStandardError()).decode(errors="replace").strip()
        if code == 0:
            self._state = "done"
        else:
            self._state = "failed"
            self._errors = "Permission was not given. Nothing was changed." if code in (126, 127) else error
            self._title, self._advice = engine.explain(self._errors)
            self._details += [line for line in error.splitlines() if line]
        self.changed.emit()

    @Slot()
    def back(self):
        if self._state != "working":
            self._state = ""
            self.changed.emit()
            self.rescan()

    @Slot()
    def restart(self):
        QProcess.startDetached("systemctl", ["reboot"])


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Install KalOS")
    app.setDesktopFileName("org.kalos.install")
    app.setWindowIcon(QIcon.fromTheme("kalos"))
    QQuickStyle.setStyle("Basic")
    install = Install()
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("install", install)
    qml.load(QUrl.fromLocalFile(os.fspath(Path(__file__).with_name("Installer.qml"))))
    if not qml.rootObjects():
        return 1
    code = app.exec()
    del qml
    return code


if __name__ == "__main__":
    sys.exit(main())
