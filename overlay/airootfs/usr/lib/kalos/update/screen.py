"""The full-screen "Updating KalOS" display during a restart. It runs apply.py and shows its progress."""
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

import core

HERE = Path(__file__).resolve().parent
STARTED = Path("/run/kalos-update/started")  # not XDG_RUNTIME_DIR: the login session changes that


class Steps:
    """How far one restart's installing is, 0 to 99, from what apply.py and pacman print."""

    def __init__(self):
        self.percent, self.unread = 2, ""
        self.span = (2, 3)  # where the transaction now running sits on the bar
        self.expected = self.seen = 0

    def feed(self, text):
        *lines, self.unread = (self.unread + text.replace("\r", "\n")).split("\n")
        for line in lines:
            self.line(line.strip())
        return self.percent

    def line(self, line):
        listed = re.match(r"Packages \((\d+)\)", line)
        if line.startswith("$ pacman"):
            words = line.split()
            self.expected = self.seen = 0
            if "-Su" in words:  # the big one
                self.span = (5, 75)
            elif "--overwrite" in words:  # kalos-system
                self.span = (88, 8)
            elif "-S" in words or "-U" in words:
                self.span = (80, 8)
        elif listed:
            self.expected, self.seen = int(listed.group(1)), 0
        elif re.match(r"(\(\s*\d+/\d+\) )?(installing|upgrading|reinstalling|downgrading) \S", line):
            self.seen += 1
        elif line.startswith("==> Running") and "(after" in line:
            self.span = (96, 2)
        base, span = self.span
        share = min(1.0, self.seen / self.expected) if self.expected else 0.0
        self.percent = max(self.percent, min(99, int(base + span * share)))


class Screen(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        plan = core.plan() or {"steps": [{"version": ""}], "done": 0}
        self._part, self._parts = plan["done"], len(plan["steps"])
        self._version = plan["steps"][-1]["version"]
        self._now = plan["steps"][plan["done"]]["version"]
        self._percent = self._part * 100 // self._parts
        self._state = "working"  # then "restarting" or "failed"
        self._steps = Steps()

    percent = Property(int, lambda self: self._percent, notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    version = Property(str, lambda self: self._version, constant=True)
    detail = Property(str, lambda self: "" if self._parts == 1 else
                      f"Part {self._part + 1} of {self._parts}: version {self._now}", constant=True)

    def start(self):
        STARTED.touch()  # tells offline.sh not to run the update again
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.finished.connect(self._finished)
        self.process.start(sys.executable, ["-u", str(HERE / "apply.py"), "offline"])
        self.process.closeWriteChannel()

    def _read(self):
        text = bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        print(text, end="", file=sys.stderr, flush=True)  # for the journal
        done = (self._part * 100 + self._steps.feed(text)) // self._parts
        self._percent = max(self._percent, min(99, done))
        self.changed.emit()

    def _finished(self, code, _status):
        self._read()
        self._state = "failed" if code else "restarting"
        if not code:
            self._percent = (self._part + 1) * 100 // self._parts
        self.changed.emit()
        # leave the last message on screen long enough to read; the service restarts after this
        QTimer.singleShot(15000 if code else 4000, QGuiApplication.quit)


def main():
    app = QGuiApplication(sys.argv)
    screen = Screen()
    qml = QQmlApplicationEngine()
    qml.rootContext().setContextProperty("updater", screen)
    qml.load(QUrl.fromLocalFile(os.fspath(HERE / "Screen.qml")))
    if not qml.rootObjects():
        return 1
    QTimer.singleShot(500, screen.start)
    code = app.exec()
    del qml
    return code


if __name__ == "__main__":
    sys.exit(main())
