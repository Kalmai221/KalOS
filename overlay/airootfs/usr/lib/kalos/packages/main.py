"""KalOS Packages. The design is in Main.qml, the package work in backend.py.

usage: main.py [search words]
"""
import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

import backend
import progress
import stats
import store
import units

LAUNCHER = str(Path(__file__).resolve().parent.parent / "launcher" / "apps.py")


class Packages(QObject):
    changed = Signal()
    logChanged = Signal()
    scriptReady = Signal(str, str)  # AUR package name, its build script ("" if it could not be read)
    _loaded = Signal(int, list, list)  # request number, results, problems
    appChanged = Signal()
    _detailed = Signal(str, list)
    _catalogued = Signal(str)
    _checked = Signal(object)  # why a change cannot start, or None

    def __init__(self, query):
        super().__init__()
        self._page = "search" if query else "home"
        self._category = ""
        self._home = store.home()
        self._app = {}        # the app whose page is open, or {}
        self._details = []
        self._source = "all"
        self._settings = units.load()
        self._sort = self._settings["sort"] if self._settings["sort"] in store.SORTS else "installs"
        self._shown_kind = "all"   # all, installed or new
        self._hide_stale = bool(self._settings["hideStale"])
        self._tracker = progress.Tracker()
        self._error = {}      # {title, text, why, retry} while an error is on screen
        self._asked = None    # the change last asked for, to try again
        self._checked.connect(self._begin)
        self._query = query
        self._results = []
        self._problems = []
        self._loading = False
        self._request = 0
        self._shown = backend.AUR_PAGE
        self._total = 0
        self._busy = ""       # what is being done, or ""
        self._outcome = ""    # how the last change ended
        self._failed = False
        self._log = ""
        self._process = None
        self._then = None     # the change waiting for its prerequisite
        self._flathub = backend.flathub_ready()
        self._loaded.connect(self._show)
        self._detailed.connect(self._show_details)
        self._catalogued.connect(self._show_catalogue)
        self._categories = store.categories()
        self._cataloguing = False
        self._note = ""
        self.catalogue()
        # on a first run the lists may still be on their way (kalos-pkglists.service)
        self._waiting = QTimer(self, interval=4000)
        self._waiting.timeout.connect(self._lists_arrived)
        if not backend.have_databases():
            self._waiting.start()

    def _lists_arrived(self):
        if backend.have_databases() and not self._cataloguing and not backend.LOCK_FILE.exists():
            self._waiting.stop()
            self.catalogue()
            if self._page != "home":
                self.reload()

    total = Property(int, lambda self: self._total, notify=changed)
    page = Property(str, lambda self: self._page, notify=changed)
    home = Property("QVariantList", lambda self: self._home, notify=changed)
    categories = Property("QVariantList", lambda self: self._categories, notify=changed)
    cataloguing = Property(bool, lambda self: self._cataloguing, notify=changed)
    note = Property(str, lambda self: self._note, notify=changed)
    category = Property(str, lambda self: self._category, notify=changed)
    app = Property("QVariantMap", lambda self: self._app, notify=appChanged)
    details = Property("QVariantList", lambda self: [self._sized(r) for r in self._details], notify=appChanged)
    source = Property(str, lambda self: self._source, notify=changed)
    sortBy = Property(str, lambda self: self._sort, notify=changed)
    showKind = Property(str, lambda self: self._shown_kind, notify=changed)
    hideStale = Property(bool, lambda self: self._hide_stale, notify=changed)

    @Slot(str)
    def setSort(self, sort):
        if sort in store.SORTS:
            self._sort, self._shown = sort, backend.AUR_PAGE
            self.reload()

    @Slot(str)
    def setShow(self, kind):
        if kind in ("all", "installed", "new"):
            self._shown_kind, self._shown = kind, backend.AUR_PAGE
            self.reload()

    @Slot(bool)
    def setHideStale(self, hide):
        self._hide_stale, self._shown = hide, backend.AUR_PAGE
        self.reload()
    query = Property(str, lambda self: self._query, notify=changed)
    results = Property("QVariantList", lambda self: [self._shown_item(r) for r in self._results], notify=changed)
    problems = Property(str, lambda self: "\n".join(self._problems), notify=changed)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    busy = Property(str, lambda self: self._busy, notify=changed)
    percent = Property(int, lambda self: self._tracker.percent, notify=changed)
    stage = Property(str, lambda self: self._tracker.stage, notify=changed)
    error = Property("QVariantMap", lambda self: self._error, notify=changed)
    settings = Property("QVariantMap", lambda self: self._settings, notify=changed)

    # ---- settings, and sizes in the chosen unit

    def _sized(self, row):
        if row["name"] in ("Size on disk", "Download"):
            return {"name": row["name"], "value": units.convert(row["value"], self._settings["units"])}
        return row

    def _shown_item(self, item):
        item = dict(item)
        if units.parse(item.get("extra", "")):
            item["extra"] = units.convert(item["extra"], self._settings["units"])
        if not self._settings["popularity"]:
            item["popularity"] = ""
        return item

    @Slot(str, "QVariant")
    def setSetting(self, key, value):
        if key == "units" and value in units.UNITS:
            self._settings[key] = value
        elif key == "sort" and value in store.SORTS:
            self._settings[key] = self._sort = value
        elif key in ("hideStale", "popularity"):
            self._settings[key] = bool(value)
            if key == "hideStale":
                self._hide_stale = bool(value)
        else:
            return
        units.save(self._settings)
        self.changed.emit()
        self.appChanged.emit()

    @Slot()
    def clearCache(self):
        """Forget the downloaded AUR list and install numbers; they are fetched again."""
        for path in (backend.AUR_CACHE, store.SORTED_CACHE, stats.CACHE):
            path.unlink(missing_ok=True)
        backend._aur = None
        self.catalogue()
        self._outcome, self._failed = "Fetching the lists again", False
        self.changed.emit()
    outcome = Property(str, lambda self: self._outcome, notify=changed)
    failed = Property(bool, lambda self: self._failed, notify=changed)
    log = Property(str, lambda self: self._log, notify=logChanged)
    flathubReady = Property(bool, lambda self: self._flathub, notify=changed)
    flatpakInstalled = Property(bool, lambda self: backend.have("flatpak"), constant=True)
    yayInstalled = Property(bool, lambda self: backend.have("yay"), constant=True)
    snapshot = Property(str, lambda self: backend.snapshot(), constant=True)

    # ---- looking

    @Slot(str)
    def open(self, page):
        if page in ("home", "categories", "installed", "updates", "settings"):
            self.closeApp()
            self._page, self._category, self._query = page, "", ""
            self._results, self._problems = [], []
            self._shown, self._total = backend.AUR_PAGE, 0
            self.reload()

    def catalogue(self):
        """Read and sort every package, without holding up the window."""
        if self._cataloguing:
            return
        self._cataloguing = True
        threading.Thread(target=lambda: self._catalogued.emit(store.load()), daemon=True).start()

    def _show_catalogue(self, problem):
        self._cataloguing, self._note = False, problem
        self._categories, self._home = store.categories(), store.home()
        self.changed.emit()
        if self._page == "category":
            self.reload()

    @Slot(str)
    def filterCategory(self, query):
        self._query, self._shown = query.strip(), backend.AUR_PAGE
        self.reload()

    @Slot()
    def more(self):
        if self._page == "category" and not self._loading and len(self._results) < self._total:
            self._shown += backend.AUR_PAGE
            self.reload()

    @Slot(str)
    def openCategory(self, key):
        self.closeApp()
        self._page, self._category, self._query = "category", key, ""
        self._results, self._problems = [], []
        self._shown, self._total = backend.AUR_PAGE, 0
        self.reload()

    @Slot("QVariantMap")
    def openApp(self, app):
        self._app, self._details = dict(app), []
        self.appChanged.emit()
        source, name = self._app["source"], self._app["name"]
        threading.Thread(target=lambda: self._detailed.emit(name, store.details(source, name)), daemon=True).start()

    @Slot()
    def closeApp(self):
        if self._app:
            self._app, self._details = {}, []
            self.appChanged.emit()

    def _show_details(self, name, rows):
        if self._app.get("name") == name:
            self._details = rows
            self.appChanged.emit()

    @Slot(str)
    def launch(self, desktop):
        if desktop:
            QProcess.startDetached("python", [LAUNCHER, "launch", desktop])

    @Slot(str)
    def setSource(self, source):
        if source == "all" or source in backend.SOURCES:
            self._source = source
            self.reload()

    @Slot(str)
    def search(self, query):
        self.closeApp()
        self._query = query.strip()
        self._page = "search" if self._query else "home"
        self.reload()

    @Slot()
    def reload(self):
        self._request += 1
        number, page, source, query, category = self._request, self._page, self._source, self._query, self._category
        self._loading = page in ("search", "installed", "updates")
        if not self._loading:
            self._results, self._problems = [], []
            if page == "home":
                self._home = store.home()
            elif page == "category":
                self._results, self._total = store.category(category, query, self._shown, self._sort, source,
                                                            self._shown_kind, self._hide_stale)
        self.changed.emit()
        if not self._loading:
            return

        sort, kind, stale = self._sort, self._shown_kind, self._hide_stale

        def work():
            try:
                if page == "search":
                    results, problems = backend.search(query, source)
                elif page == "installed":
                    results, problems = backend.installed(source), []
                else:
                    results, problems = backend.updates()
                    results = [r for r in results if source in ("all", r["source"])]
            except Exception as error:  # show it rather than spin for ever
                results, problems = [], [f"Something went wrong: {error}"]
            shown = store.arrange(store.decorate(results), sort, kind if page == "search" else "all", stale,
                                  query if page == "search" else "")
            self._loaded.emit(number, shown, problems)

        threading.Thread(target=work, daemon=True).start()

    def _show(self, number, results, problems):
        if number == self._request:  # a newer question replaces older answers
            self._results, self._problems, self._loading = results, problems, False
            self.changed.emit()

    @Slot(str)
    def readScript(self, name):
        threading.Thread(target=lambda: self.scriptReady.emit(name, backend.build_script(name)), daemon=True).start()

    # ---- changing: one thing at a time, with its output on screen

    @Slot(str, str, str, str)
    def run(self, action, source, name, scope):
        if self._busy:
            return
        if not backend.command(action, source, name, scope):
            self._fail("That is not possible here", "This change cannot be made on this system.", "", False)
            return
        verbs = {"install": "Installing", "remove": "Removing", "update": "Updating",
                 "refresh": "Refreshing the package lists", "enable-flathub": "Switching Flathub on"}
        self._busy = f"{verbs.get(action, action)} {name}".strip()
        self._asked = (action, source, name, scope)
        self._outcome, self._failed, self._error = "", False, {}
        self._tracker = progress.Tracker(action)
        self._tracker.stage = "Checking there is room"
        self._log = ""
        self.logChanged.emit()
        self.changed.emit()
        unit = self._settings["units"]

        def check():  # asking pacman about sizes takes a moment
            try:
                problem = progress.blocker(action, source, name, backend.output, unit)
            except Exception:  # a check that cannot be made is not a reason to refuse
                problem = None
            self._checked.emit(problem)

        threading.Thread(target=check, daemon=True).start()

    def _begin(self, problem):
        if problem:
            self._busy = ""
            self._fail(problem[0], problem[1], "", True)
            return
        action, source, name, scope = self._asked
        command = backend.command(action, source, name, scope)
        self._log = "$ " + " ".join(command) + chr(10)
        first = backend.prerequisite(action, source)
        self._then = None
        if first:  # run it, and the change itself when it has worked
            self._then, command = command, first
            self._busy = f"Fetching the build tools, then {self._busy.lower()}"
            self._log = "$ " + " ".join(command) + chr(10)
        self._start(command)

    def _fail(self, title, text, why, retry):
        self._failed, self._outcome = True, title
        self._error = {"title": title, "text": text, "why": why, "retry": retry}
        self.changed.emit()

    @Slot()
    def dismissError(self):
        self._error = {}
        self.changed.emit()

    @Slot()
    def retry(self):
        if self._asked and not self._busy:
            self.run(*self._asked)

    @Slot()
    def dismissOutcome(self):
        self._outcome, self._failed = "", False
        self.changed.emit()

    def _start(self, command):
        process = QProcess(self)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("LC_ALL", "C.UTF-8")
        process.setProcessEnvironment(environment)
        process.setProcessChannelMode(QProcess.MergedChannels)
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._broke)
        self._process = process
        self.logChanged.emit()
        self.changed.emit()
        process.start(command[0], command[1:])
        process.closeWriteChannel()  # nothing here can answer a question, so never wait for one

    def _read(self):
        text = bytes(self._process.readAllStandardOutput()).decode(errors="replace").replace("\r", "\n")
        self._log = (self._log + text)[-20000:]
        self.logChanged.emit()
        before = (self._tracker.percent, self._tracker.stage)
        if self._tracker.feed(text) != before:
            self.changed.emit()

    def _finished(self, code, _status):
        self._read()
        if code == 0 and self._then:
            command, self._then = self._then, None
            self._log += "$ " + " ".join(command) + chr(10)
            self.logChanged.emit()
            self._tracker = progress.Tracker(self._asked[0])
            self._start(command)
            return
        self._then = None
        done = self._busy
        self._busy = ""
        if code == 0:
            self._tracker.reach(100, "Done")
            self._failed, self._outcome = False, f"Done: {done.lower()}."
        else:
            title, advice, why = progress.explain(self._log, code)
            self._fail(title, advice, why, True)
        self._flathub = backend.flathub_ready()
        self.changed.emit()
        if done.startswith("Refreshing"):
            self.catalogue()
        self.reload()
        if self._app:  # the open page shows the new state
            installed = self._app["name"] in backend.installed_names() or self._app["name"] in backend.flatpaks_installed()
            self.openApp(dict(self._app, installed=installed))

    def _broke(self, error):
        if error == QProcess.FailedToStart:
            self._busy = ""
            self._fail("The program could not be started", "Something this needs is missing from the system.", "", False)


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("KalOS Packages")
    app.setDesktopFileName("org.kalos.packages")
    app.setWindowIcon(QIcon.fromTheme("system-software-install"))
    QQuickStyle.setStyle("Basic")
    packages = Packages(" ".join(sys.argv[1:]))
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("pkg", packages)
    engine.load(QUrl.fromLocalFile(os.fspath(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    if packages._query:
        packages.reload()
    code = app.exec()
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
