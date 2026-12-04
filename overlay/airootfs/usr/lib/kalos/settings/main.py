"""KalOS Settings. The design is in Main.qml, the system work in backend.py.

usage: main.py [page]
"""
import os
import sys
import threading
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "update"))

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

import backend
import ui as update_ui

APP_VERSION = "0.1.0"
KEEP_SECONDS = 15  # a screen change is undone unless it is confirmed


class Settings(QObject):
    pageChanged = Signal()
    dataChanged = Signal()
    pendingChanged = Signal()
    messageChanged = Signal()
    finished = Signal(str)  # a slow change is done; sent from its thread

    def __init__(self, page):
        super().__init__()
        self._page = page if page in backend.READERS else "appearance"
        self._data = backend.READERS[self._page]()
        self._undo = None
        self._seconds = 0
        self._countdown = QTimer(self, interval=1000)
        self._countdown.timeout.connect(self._tick)
        self._message = ""
        self.finished.connect(self._done)

    page = Property(str, lambda self: self._page, notify=pageChanged)
    data = Property("QVariantMap", lambda self: self._data, notify=dataChanged)
    secondsLeft = Property(int, lambda self: self._seconds, notify=pendingChanged)
    appVersion = Property(str, lambda self: APP_VERSION, constant=True)
    message = Property(str, lambda self: self._message, notify=messageChanged)

    def _show(self, text):
        self._message = text
        self.messageChanged.emit()

    def _done(self, text):
        if text:
            self._show(text)
        self.refresh()

    @Slot(str)
    def open(self, page):
        if page in backend.READERS:
            self._page = page
            self._data = backend.READERS[page]()
            self._show("")
            self.dataChanged.emit()  # before pageChanged, so the new page sees its own data
            self.pageChanged.emit()

    @Slot()
    def refresh(self):
        data = backend.READERS[self._page]()
        if data != self._data:
            self._data = data
            self.dataChanged.emit()

    @Slot(str, "QVariant")
    def set(self, key, value):
        if isinstance(value, float) and value.is_integer() and key != "animation":
            value = int(value)  # QML numbers arrive as floats
        if key.startswith("screen.rotate."):  # tried first, like resolution and scale
            self.tryScreen("rotate", key.rsplit(".", 1)[1], value)
            return
        if "." in key:  # may wait for the password window, so not on the interface thread
            if hasattr(value, "toVariant"):
                value = value.toVariant()
                if isinstance(value, float) and value.is_integer():
                    value = int(value)
            self._show("")
            threading.Thread(target=self._apply, args=(key, value), daemon=True).start()
            return
        backend.set_value(key, value)
        QTimer.singleShot(350, self.refresh)  # give the system a moment to apply it

    def _apply(self, key, value):
        message = backend.set_value(key, value)
        time.sleep(0.35)
        self.finished.emit(message or "")

    # ---- screen changes are tried first, then kept or undone
    @Slot(str, str, "QVariant")
    def tryScreen(self, key, name, value):
        if self._undo:
            return
        if key == "scale":
            value = int(value) if float(value).is_integer() else float(value)
        apply, undo = backend.screen_command(key, name, value)
        if not apply or apply == undo:
            return
        self._apply_screen(apply)
        self._undo, self._seconds = undo, KEEP_SECONDS
        self._countdown.start()
        self.pendingChanged.emit()
        QTimer.singleShot(500, self.refresh)

    def _apply_screen(self, argument):
        backend.run("kscreen-doctor", argument)
        backend.system.align_pointer()

    def _tick(self):
        self._seconds -= 1
        if self._seconds <= 0:
            self.revertScreen()
        else:
            self.pendingChanged.emit()

    @Slot()
    def keepScreen(self):
        self._countdown.stop()
        self._undo, self._seconds = None, 0
        self.pendingChanged.emit()

    @Slot()
    def revertScreen(self):
        undo = self._undo
        self.keepScreen()
        if undo:
            self._apply_screen(undo)
            QTimer.singleShot(500, self.refresh)


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("KalOS Settings")
    app.setApplicationVersion(APP_VERSION)
    app.setDesktopFileName("org.kalos.settings")
    app.setWindowIcon(QIcon.fromTheme("preferences-system"))
    QQuickStyle.setStyle("Basic")  # we draw our own controls

    settings = Settings(sys.argv[1] if len(sys.argv) > 1 else "appearance")
    app.aboutToQuit.connect(settings.revertScreen)  # never leave an unconfirmed screen change
    engine = QQmlApplicationEngine()
    updater = update_ui.Updater()
    settings.pageChanged.connect(lambda: updater.check() if settings.page == "updates" else None)
    engine.rootContext().setContextProperty("sys", settings)
    engine.rootContext().setContextProperty("upd", updater)
    engine.load(QUrl.fromLocalFile(os.fspath(Path(__file__).with_name("Main.qml"))))
    if not engine.rootObjects():
        return 1
    if settings.page == "updates":
        updater.check()
    code = app.exec()
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
