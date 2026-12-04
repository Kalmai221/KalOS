"""The Software Update page of KalOS Settings: checking, downloading, progress and errors."""
import re
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, Signal, Slot

import core

# after our own folders, so that nothing in the packages app takes the place of a module here
sys.path.append(str(Path(__file__).resolve().parent.parent / "packages"))
import progress  # noqa: E402

COMMAND = ["/usr/bin/pkexec", "/usr/bin/python", "-u", str(Path(__file__).with_name("apply.py")), "prepare"]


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
        self._done = core.plan() is not None  # downloaded, waiting for a restart
        self._error = {}
        last = core.result()
        if last and not last.get("ok") and not self._done:
            self._error = {"title": f"KalOS {last.get('version', '')} was not installed", "text":
                           "The update did not finish during the restart. You can try again.", "why": str(last.get("why", ""))}
        self._log = ""
        self._process = None
        self._reset()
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
    percent = Property(int, lambda self: self._percent, notify=changed)

    def _reset(self):
        self._tracker = progress.Tracker()
        self._part, self._parts, self._percent = 0, 1, 0
        self._span = (0, 5)  # where the transaction now running sits on one part's bar
        self._unread = ""

    def _follow(self, text):
        """One bar for the whole download: apply.py says which part and which pacman command."""
        *lines, self._unread = (self._unread + text).split("\n")
        for line in lines:
            part = re.match(r"==> Part (\d+) of (\d+)", line)
            if part:
                self._part, self._parts, self._span = int(part.group(1)) - 1, int(part.group(2)), (0, 5)
            elif line.startswith("$ pacman"):
                self._tracker = progress.Tracker()
                words = line.split()
                self._span = (5, 85) if "-Suw" in words else (90, 9) if "-Sw" in words else (0, 5)
            else:
                self._tracker.feed(line + "\n")
            base, span = self._span
            share = min(1.0, max(0.0, (self._tracker.percent - 2) / 44))  # 46 is where a download ends
            done = (self._part * 100 + base + span * share) / self._parts
            self._percent = max(self._percent, min(99, int(done)))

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
        self._busy, self._done, self._error, self._log = True, False, {}, ""
        self._reset()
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
        self._follow(text)
        self.changed.emit()

    def _finished(self, code, _status):
        self._read()
        if code:
            self._fail(*progress.explain(self._log, code))
            return
        self._busy, self._done = False, core.plan() is not None
        self.changed.emit()

    @Slot()
    def restart(self):
        QProcess.startDetached("/usr/bin/systemctl", ["reboot"])

    def _broke(self, error):
        if error == QProcess.FailedToStart:
            self._fail("The update could not be started", "Something it needs is missing from the system.", "")

    def _fail(self, title, text, why):
        self._busy = False
        self._error = {"title": title, "text": text, "why": why}
        self.changed.emit()
