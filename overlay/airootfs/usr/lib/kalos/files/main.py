"""KalOS Files: the file explorer. This is the backend; the design is in Main.qml."""
import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import (Property, QFile, QFileSystemWatcher, QMimeDatabase, QObject, QProcess,
                            QSettings, QSize, QStandardPaths, QUrl, Signal, Slot)
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickControls2 import QQuickStyle

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
from sysinfo import versions  # noqa: E402

APP_VERSION = "0.1.0"  # KalOS Files itself; raise it when the app changes
HOME = str(Path.home())
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
# Saved in ~/.config/KalOS/Files.conf
DEFAULTS = {
    # look
    "view": "grid", "iconSize": 66, "accent": "#7c6cff", "solid": False,
    "showSidebar": True, "showStatus": True, "thumbnails": True,
    # what is listed
    "showHidden": False, "showExtensions": True, "showDetails": True, "folderCounts": False, "showDates": False,
    # order
    "sortBy": "name", "reverse": False, "foldersFirst": True,
    # behaviour
    "startIn": "home", "singleClick": False, "rememberSize": True, "confirmTrash": False,
}


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


class Icons(QQuickImageProvider):
    """image://icon/<theme icon name>, so QML can use the system icon theme."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Pixmap)

    def requestPixmap(self, name, size, requested):
        side = requested.width() if requested.width() > 0 else 64
        icon = QIcon.fromTheme(name, QIcon.fromTheme("text-x-generic"))
        pixmap = icon.pixmap(QSize(side, side))
        return pixmap if not pixmap.isNull() else QPixmap(side, side)


class Backend(QObject):
    changed = Signal()
    failed = Signal(str)
    optionsChanged = Signal()
    adminResult = Signal(str)

    def __init__(self, start=None):
        super().__init__()
        self._back, self._forward = [], []
        self._filter = ""
        self._store = QSettings("KalOS", "Files")
        self._options = {k: self._store.value(k, v, type=type(v)) for k, v in DEFAULTS.items()}
        start = start or self._start_folder()
        self._path = start if os.path.isdir(start) else HOME
        self._admin = None
        self._entries = []
        self._mime = QMimeDatabase()
        self._watcher = QFileSystemWatcher()
        self._watcher.directoryChanged.connect(lambda _: self.refresh())
        self._watch()
        self.refresh()

    # ---- state read by QML
    path = Property(str, lambda self: self._path, notify=changed)
    entries = Property("QVariantList", lambda self: self._entries, notify=changed)
    canBack = Property(bool, lambda self: bool(self._back), notify=changed)
    canForward = Property(bool, lambda self: bool(self._forward), notify=changed)
    options = Property("QVariantMap", lambda self: self._options, notify=optionsChanged)

    @Slot(str, "QVariant")
    def setOption(self, key, value):
        if key not in DEFAULTS:
            return
        value = type(DEFAULTS[key])(value)
        if self._options[key] == value:
            return
        self._options = {**self._options, key: value}
        self._store.setValue(key, value)
        self.optionsChanged.emit()
        self.refresh()

    @Slot()
    def resetOptions(self):
        for key, value in DEFAULTS.items():
            self.setOption(key, value)

    def _start_folder(self):
        choice = self._options["startIn"]
        if choice == "last":
            return self._store.value("lastFolder", HOME, type=str)
        if choice == "downloads":
            return QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        return HOME

    # ---- window size (Wayland does not let apps choose their position)
    def _window_size(self):
        if not self._options["rememberSize"]:
            return QSize(940, 600)
        return self._store.value("windowSize", QSize(940, 600), type=QSize)

    windowSize = Property(QSize, _window_size, constant=True)
    versions = Property("QVariantList", lambda self: versions(), constant=True)
    appVersion = Property(str, lambda self: APP_VERSION, constant=True)

    @Slot(int, int)
    def saveWindowSize(self, width, height):
        self._store.setValue("windowSize", QSize(width, height))

    def _crumbs(self):
        current = Path(self._path)
        chain = [current, *current.parents]
        if current == Path(HOME) or Path(HOME) in current.parents:
            chain = chain[: chain.index(Path(HOME)) + 1]
        names = {HOME: "Home", "/": "System"}
        return [{"name": names.get(str(p), p.name), "path": str(p)} for p in reversed(chain)]

    crumbs = Property("QVariantList", _crumbs, notify=changed)

    def _places(self):
        where = QStandardPaths.writableLocation
        wanted = [
            ("Home", HOME, "user-home"),
            ("Desktop", where(QStandardPaths.DesktopLocation), "user-desktop"),
            ("Documents", where(QStandardPaths.DocumentsLocation), "folder-documents"),
            ("Downloads", where(QStandardPaths.DownloadLocation), "folder-download"),
            ("Pictures", where(QStandardPaths.PicturesLocation), "folder-pictures"),
            ("Music", where(QStandardPaths.MusicLocation), "folder-music"),
            ("Videos", where(QStandardPaths.MoviesLocation), "folder-videos"),
            ("System", "/", "drive-harddisk"),
        ]
        return [{"name": n, "path": p, "icon": i} for n, p, i in wanted if os.path.isdir(p)]

    places = Property("QVariantList", _places, constant=True)

    # ---- navigation
    def _watch(self):
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        self._watcher.addPath(self._path)

    def _show(self, path):
        self._path, self._filter = path, ""
        self._store.setValue("lastFolder", path)
        self._watch()
        self.refresh()

    @Slot(str)
    def go(self, path):
        path = os.path.abspath(path)
        if path == self._path:
            return
        if not os.path.isdir(path) or not os.access(path, os.R_OK | os.X_OK):
            self.failed.emit("You don't have access to that folder.")
            return
        self._back.append(self._path)
        self._forward.clear()
        self._show(path)

    @Slot()
    def back(self):
        if self._back:
            self._forward.append(self._path)
            self._show(self._back.pop())

    @Slot()
    def forward(self):
        if self._forward:
            self._back.append(self._path)
            self._show(self._forward.pop())

    @Slot()
    def up(self):
        self.go(os.path.dirname(self._path))

    @Slot(str)
    def setFilter(self, text):
        self._filter = text.lower()
        self.refresh()

    @Slot()
    def toggleHidden(self):
        self.setOption("showHidden", not self._options["showHidden"])

    @Slot()
    def refresh(self):
        found = []
        try:
            with os.scandir(self._path) as scan:
                for item in scan:
                    if (not self._options["showHidden"] and item.name.startswith(".")) or self._filter not in item.name.lower():
                        continue
                    found.append(self._describe(item))
        except OSError as error:
            self.failed.emit(error.strerror or str(error))
        by = self._options["sortBy"]
        found.sort(key=lambda e: e["name"].lower())
        if by == "size":
            found.sort(key=lambda e: e["size"], reverse=True)  # largest first
        elif by == "modified":
            found.sort(key=lambda e: e["modified"], reverse=True)  # newest first
        elif by == "type":
            found.sort(key=lambda e: os.path.splitext(e["name"])[1].lower())
        if self._options["reverse"]:
            found.reverse()
        if self._options["foldersFirst"]:
            found.sort(key=lambda e: not e["isDir"])
        self._entries = found
        self.changed.emit()

    def _describe(self, item):
        is_dir = item.is_dir()
        suffix = os.path.splitext(item.name)[1].lower()
        try:
            info = item.stat()
            size, modified = (0 if is_dir else info.st_size), info.st_mtime
        except OSError:
            size, modified = 0, 0
        label = item.name
        if is_dir:
            special = {p["path"]: p["icon"] for p in self._places()}
            icon, detail = special.get(item.path, "folder"), "Folder"
            if self._options["folderCounts"]:
                detail = self._count(item.path)
        else:
            mime = self._mime.mimeTypeForFile(item.path, QMimeDatabase.MatchExtension)
            icon = mime.iconName()
            detail = human_size(size)
            if not self._options["showExtensions"]:
                label = os.path.splitext(item.name)[0]
        wants_thumb = self._options["thumbnails"] and not is_dir and suffix in IMAGE_TYPES
        thumb = QUrl.fromLocalFile(item.path).toString() if wants_thumb else ""
        date = time.strftime("%d %b %Y", time.localtime(modified)) if modified else ""
        return {"name": item.name, "label": label, "path": item.path, "isDir": is_dir, "icon": icon,
                "detail": detail, "thumb": thumb, "size": size, "modified": modified, "date": date}

    def _count(self, folder):
        try:
            with os.scandir(folder) as scan:
                n = sum(1 for e in scan if self._options["showHidden"] or not e.name.startswith("."))
        except OSError:
            return "Folder"  # not allowed to look inside
        return f"{n} item" if n == 1 else f"{n} items"

    # ---- actions (nothing here overwrites or permanently deletes)
    @Slot(str)
    def open(self, path):
        if os.path.isdir(path):
            self.go(path)
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.failed.emit("Nothing is set up to open this file.")

    def _target(self, folder, name):
        name = name.strip()
        if name in ("", ".", "..") or "/" in name:
            self.failed.emit("That name isn't allowed.")
            return None
        target = os.path.join(folder, name)
        if os.path.lexists(target):
            self.failed.emit(f"“{name}” already exists.")
            return None
        return target

    @Slot(str)
    def newFolder(self, name):
        target = self._target(self._path, name)
        if target:
            try:
                os.mkdir(target)
            except PermissionError:
                self._as_admin(["/usr/bin/mkdir", "--", target])
            except OSError as error:
                self.failed.emit(error.strerror)
            self.refresh()

    @Slot(str, str)
    def rename(self, path, name):
        if name.strip() == os.path.basename(path):
            return
        target = self._target(os.path.dirname(path), name)
        if target:
            try:
                os.rename(path, target)
            except PermissionError:
                self._as_admin(["/usr/bin/mv", "-nT", "--", path, target])  # -n: never overwrite
            except OSError as error:
                self.failed.emit(error.strerror)
            self.refresh()

    # ---- administrator actions: polkit shows the password popup
    def _as_admin(self, command):
        if self._admin is not None:
            self.failed.emit("An administrator request is already open.")
            return
        self._admin = QProcess(self)
        self._admin.finished.connect(self._admin_done)
        self._admin.errorOccurred.connect(self._admin_error)
        self._admin.start("pkexec", command)  # argument list, no shell
        self.adminResult.emit("Waiting for the password prompt…")

    def _admin_done(self, code, _status=None):
        messages = {0: "Authorised.", 126: "Prompt cancelled.", 127: "Not authorised (cancelled, or the password was refused)."}
        message = messages.get(code, f"The administrator command failed ({code}).")
        self._admin.deleteLater()
        self._admin = None
        self.adminResult.emit(message)
        if code:
            self.failed.emit(message)
        self.refresh()

    def _admin_error(self, error):
        if error == QProcess.FailedToStart:  # no "finished" signal in this case
            self._admin_done(-1)

    @Slot()
    def testAdmin(self):
        self._as_admin(["/usr/bin/true"])  # does nothing; only shows the prompt

    @Slot(str)
    def trash(self, path):
        if not QFile(path).moveToTrash():
            self.failed.emit("Couldn't move that to the Trash.")
        self.refresh()


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("KalOS Files")
    app.setApplicationVersion(APP_VERSION)
    app.setDesktopFileName("org.kalos.files")
    QQuickStyle.setStyle("Basic")  # we draw our own controls

    start = None  # use the "open in" setting
    if len(sys.argv) > 1:
        url = QUrl.fromUserInput(sys.argv[1], os.getcwd())
        start = url.toLocalFile() or None

    backend = Backend(start)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", Icons())
    engine.rootContext().setContextProperty("fs", backend)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    code = app.exec()
    del engine  # before the backend, so QML never sees it disappear
    return code


if __name__ == "__main__":
    sys.exit(main())
