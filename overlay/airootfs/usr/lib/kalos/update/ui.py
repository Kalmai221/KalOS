"""The Software Update page of KalOS Settings: checking, installing, progress and errors."""
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, Signal, Slot

import core

# after our own folders, so that nothing in the packages app takes the place of a module here
sys.path.append(str(Path(__file__).resolve().parent.parent / "packages"))
import progress  # noqa: E402

COMMAND = ["/usr/bin/pkexec", "/usr/bin/python", "-u", str(Path(__file__).with_name("apply.py"))]
HALF = "==> Installing"  # apply.py says this once everything is downloaded


class Updater(QObject):
    changed = Signal()
    _checked = Signal(object)
    _ready = Signal(object)  # why the update cannot start, or None

    def __init__(self):
        super().__init__()
        version, snapshot = core.installed()
        self._info = {"version": version, "snapshot": snapshot, "update": None, "problem": "", "checked": False}
        self._checking = False
        self._busy = False
        self._done = False
        self._error = {}
        self._log = ""
        self._process = None
        self._tracker = progress.Tracker()
        self._installing = False
        self._checked.connect(self._show)
        self._ready.connect(self._begin)

    info = Property("QVariantMap", lambda self: self._info, notify=changed)
    live = Property(bool, lambda self: core.live(), constant=True)
    checking = Property(bool, lambda self: self._checking, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    done = Property(bool, lambda self: self._done, notify=changed)
    error = Property("QVariantMap", lambda self: self._error, notify=changed)
    log = Property(str, lambda self: self._log, notify=changed)
    stage = Property(str, lambda self: self._tracker.stage, notify=changed)
    # downloading is the first half of the bar, installing the second
    percent = Property(int, lambda self: (50 if self._installing else 0) + self._tracker.percent // 2, notify=changed)

    @Slot()
    def check(self):
        if self._checking or self._busy or core.live():
            return
        self._checking, self._error = True, {}
        self.changed.emit()
        threading.Thread(target=lambda: self._checked.emit(core.check()), daemon=True).start()

    def _show(self, state):
        self._info, self._checking = dict(state, checked=True), False
        self.changed.emit()

    @Slot()
    def install(self):
        if self._busy or core.live():
            return
        self._busy, self._done, self._error, self._log, self._installing = True, False, {}, "", False
        self._tracker = progress.Tracker()
        self._tracker.stage = "Checking there is room"
        self.changed.emit()

        def check():
            try:
                problem = progress.blocker("update", "kalos", "kalos", lambda *_: "")
            except Exception:  # a check that cannot be made is not a reason to refuse
                problem = None
            self._ready.emit(problem)

        threading.Thread(target=check, daemon=True).start()

    def _begin(self, problem):
        if problem:
            self._fail(problem[0], problem[1], "")
            return
        process = QProcess(self)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("LC_ALL", "C.UTF-8")
        process.setProcessEnvironment(environment)
        process.setProcessChannelMode(QProcess.MergedChannels)
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._broke)
        self._process = process
        process.start(COMMAND[0], COMMAND[1:])
        process.closeWriteChannel()  # nothing here can answer a question, so never wait for one

    def _read(self):
        text = bytes(self._process.readAllStandardOutput()).decode(errors="replace").replace("\r", "\n")
        self._log = (self._log + text)[-20000:]
        if not self._installing and HALF in self._log:
            self._installing, self._tracker = True, progress.Tracker()
            text = text.split(HALF, 1)[-1]
        self._tracker.feed(text)
        self.changed.emit()

    def _finished(self, code, _status):
        self._read()
        if code:
            self._fail(*progress.explain(self._log, code))
            return
        self._busy, self._done = False, True
        version, snapshot = core.installed()
        self._info = dict(self._info, version=version, snapshot=snapshot, update=None)
        self.changed.emit()

    def _broke(self, error):
        if error == QProcess.FailedToStart:
            self._fail("The update could not be started", "Something it needs is missing from the system.", "")

    def _fail(self, title, text, why):
        self._busy = False
        self._error = {"title": title, "text": text, "why": why}
        self.changed.emit()
