"""KalOS password window: the polkit authentication agent for the desktop session.

polkit asks over D-Bus; the checking is done by polkit itself (PolkitAgent.Session talks to its
privileged helper). We do not use PolkitAgent.Listener: from Python it crashes when a request ends.
This program only shows the question and passes the typed answer on; it never stores or logs it.
"""
import ctypes
import os
import pwd
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Polkit", "1.0")
gi.require_version("PolkitAgent", "1.0")
from gi.repository import Gio, GLib, Polkit, PolkitAgent  # noqa: E402

from PySide6.QtCore import Property, QObject, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

MAX_TRIES = 3  # system logins lock the account for a while after a few failures

AUTHORITY = "org.freedesktop.PolicyKit1"
AUTHORITY_PATH = "/org/freedesktop/PolicyKit1/Authority"
AGENT_PATH = "/org/kalos/PolicyKit1/AuthenticationAgent"
AGENT_XML = """<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
  <method name="BeginAuthentication">
    <arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
    <arg type="a{ss}" direction="in"/><arg type="s" direction="in"/><arg type="a(sa{sv})" direction="in"/>
  </method>
  <method name="CancelAuthentication"><arg type="s" direction="in"/></method>
</interface></node>"""


def has_no_password(uid):
    """PAM accepts such an account at once, so the window must ask for a click first."""
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        return False
    try:  # passwd reports the state of your own account without extra rights
        status = subprocess.run(["passwd", "-S", name], capture_output=True, text=True, timeout=5).stdout.split()
        if len(status) > 1:
            return status[1] == "NP"
    except (OSError, subprocess.SubprocessError):
        pass
    try:  # other accounts: the list written at boot
        return name in Path("/run/kalos/nopassword").read_text().split()
    except OSError:
        return False


class Request:
    def __init__(self, action_id, message, cookie, uids, invocation):
        self.action_id = action_id
        self.message = message
        self.cookie = cookie
        self.invocation = invocation  # answered when the request is over
        # Ask for the current user if they may approve this, otherwise the first who can.
        self.uid = os.getuid() if os.getuid() in uids else uids[0]


class Dialog(QObject):
    """The state shown by Main.qml."""
    changed = Signal()
    cleared = Signal()  # empty the password box

    def __init__(self):
        super().__init__()
        self.queue = []
        self.session = None
        self.tries = 0
        self._busy = False
        self._error = ""
        self._prompt = "Password"
        self._secret = True
        self._confirm = False  # an account without a password: just Allow or Cancel

    def _current(self):
        return self.queue[0] if self.queue else None

    def _text(self, name):
        request = self._current()
        return getattr(request, name) if request else ""

    active = Property(bool, lambda self: bool(self.queue), notify=changed)
    message = Property(str, lambda self: self._text("message"), notify=changed)
    actionId = Property(str, lambda self: self._text("action_id"), notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    prompt = Property(str, lambda self: self._prompt, notify=changed)
    secret = Property(bool, lambda self: self._secret, notify=changed)
    confirm = Property(bool, lambda self: self._confirm, notify=changed)

    @Property(str, notify=changed)
    def userName(self):
        request = self._current()
        if not request:
            return ""
        try:
            entry = pwd.getpwuid(request.uid)
        except KeyError:
            return str(request.uid)
        return entry.pw_gecos.split(",")[0] or entry.pw_name

    # --- one request at a time ---

    def add(self, request):
        self.queue.append(request)
        if len(self.queue) == 1:
            self._begin()

    def withdraw(self, cookie):
        for request in list(self.queue):
            if request.cookie == cookie:
                self.finish(request, dismissed=True)

    def _begin(self):
        self.tries = 0
        self._error = ""
        self._confirm = has_no_password(self._current().uid)
        if self._confirm:
            self._busy = False  # nothing starts until Allow is pressed
        else:
            self._start_session()
        self.cleared.emit()
        self.changed.emit()

    def _start_session(self):
        request = self._current()
        self._busy = True
        self._prompt = "Password"
        self._secret = True
        session = PolkitAgent.Session.new(Polkit.UnixUser.new(request.uid), request.cookie)
        session.connect("request", self._on_request)
        session.connect("show-error", self._on_message)
        session.connect("show-info", self._on_message)
        session.connect("completed", self._on_completed)
        self.session = session
        session.initiate()

    def _on_request(self, session, prompt, echo_on):
        if session is not self.session:
            return
        self._confirm = False
        self._prompt = prompt.strip().rstrip(":") or "Password"
        self._secret = not echo_on
        self._busy = False
        self.changed.emit()

    def _on_message(self, session, text):
        if session is self.session:  # keep earlier lines, e.g. why the account is locked
            if text not in self._error:
                self._error = "\n".join(line for line in (self._error, text) if line)
            self.changed.emit()

    def _on_completed(self, session, gained):
        if session is not self.session:
            return
        request = self._current()
        if gained:
            self.finish(request)
            return
        self.tries += 1
        if self.tries >= MAX_TRIES:
            self.finish(request)  # polkit sees that nothing was authorised
            return
        self._error = "That didn't work. Check the password and try again."
        self._start_session()
        self.cleared.emit()
        self.changed.emit()

    @Slot(str)
    def submit(self, answer):
        if self._confirm and not self.session and self._current():
            self._start_session()
            self.changed.emit()
        elif self.session and not self._busy:
            self._busy = True
            self._error = ""
            self.changed.emit()
            self.session.response(answer)

    @Slot()
    def cancel(self):
        request = self._current()
        if request:
            self.finish(request, dismissed=True)

    def finish(self, request, dismissed=False):
        if request not in self.queue:
            return
        was_current = request is self._current()
        self.queue.remove(request)
        if was_current:
            self._confirm = False
        if was_current and self.session:
            session, self.session = self.session, None  # ignore its remaining signals
            if dismissed:
                session.cancel()
        if dismissed:
            request.invocation.return_dbus_error(
                "org.freedesktop.PolicyKit1.Error.Cancelled", "The password window was closed")
        else:
            request.invocation.return_value(None)
        if was_current:
            self.cleared.emit()
            if self.queue:
                self._begin()
        self.changed.emit()


class Agent:
    """The D-Bus object polkit calls when something needs a password."""

    def __init__(self, dialog):
        self.dialog = dialog
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        interface = Gio.DBusNodeInfo.new_for_xml(AGENT_XML).interfaces[0]
        self.bus.register_object(AGENT_PATH, interface, self._called, None, None)

    def _ask_bus(self, name, path, interface, method, arguments):
        return self.bus.call_sync(name, path, interface, method, arguments, None,
                                  Gio.DBusCallFlags.NONE, -1, None)

    def register(self):
        session = os.environ.get("XDG_SESSION_ID") or Polkit.UnixSession.new_for_process_sync(
            os.getpid(), None).get_session_id()
        language = os.environ.get("LANG", "en_US.UTF-8")
        subject = ("unix-session", {"session-id": GLib.Variant("s", session)})
        self._ask_bus(AUTHORITY, AUTHORITY_PATH, AUTHORITY + ".Authority", "RegisterAuthenticationAgent",
                      GLib.Variant("((sa{sv})ss)", (subject, language, AGENT_PATH)))

    def _from_polkit(self, sender):
        """Only polkit may open this window, or any program could fake a password question."""
        owner = self._ask_bus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                              "GetNameOwner", GLib.Variant("(s)", (AUTHORITY,)))
        return sender == owner.unpack()[0]

    def _called(self, connection, sender, path, interface, method, parameters, invocation):
        if not self._from_polkit(sender):
            invocation.return_dbus_error("org.freedesktop.DBus.Error.AccessDenied", "Only polkit may call this")
            return
        if method == "CancelAuthentication":
            self.dialog.withdraw(parameters.unpack()[0])
            invocation.return_value(None)
            return
        action_id, message, _icon, _details, cookie, identities = parameters.unpack()
        uids = [values["uid"] for kind, values in identities if kind == "unix-user"]
        if not uids:
            invocation.return_dbus_error("org.freedesktop.PolicyKit1.Error.Failed", "Nobody can approve this")
            return
        self.dialog.add(Request(action_id, message, cookie, uids, invocation))


def protect_memory():
    """No crash dumps or debugger attachment: memory can hold a typed password."""
    ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE = 0


def main():
    protect_memory()
    app = QGuiApplication(sys.argv)  # Qt runs the GLib main loop that polkit needs
    app.setApplicationName("KalOS Security")
    app.setDesktopFileName("org.kalos.auth")
    app.setWindowIcon(QIcon.fromTheme("dialog-password"))
    app.setQuitOnLastWindowClosed(False)

    dialog = Dialog()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("auth", dialog)
    engine.load(str(Path(__file__).with_name("Main.qml")))
    if not engine.rootObjects():
        return 1  # the start script then falls back to the KDE agent

    try:
        agent = Agent(dialog)
        agent.register()
    except GLib.Error as error:
        print(f"Could not register as the password agent: {error.message}", file=sys.stderr)
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
