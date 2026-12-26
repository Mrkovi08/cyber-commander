"""Fájlküldés telefonra Bluetoothon (OBEX Object Push, a bluez-obex szolgáltatáson át)."""
import os
import re
import subprocess
import time

from PyQt6.QtCore import QEventLoop, QObject, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage, QDBusObjectPath

from fileops import Cancelled, Job

SERVICE = "org.bluez.obex"
PROPERTIES = "org.freedesktop.DBus.Properties"
OBJECT_PUSH = "00001105-0000-1000-8000-00805f9b34fb"


def _ctl(*args):
    try:
        return subprocess.run(["bluetoothctl", *args], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def devices():
    """A párosított eszközök, amelyek tudnak fájlt fogadni."""
    found = []
    for mac, name in re.findall(r"^Device ([0-9A-F:]{17}) (.+)$", _ctl("devices", "Paired"), re.M):
        if OBJECT_PUSH in _ctl("info", mac):
            found.append({"mac": mac, "name": name})
    return found


class _Watcher(QObject):
    """A folyamatban lévő átvitelek állapota a D-Bus jelzésekből."""

    def __init__(self):
        super().__init__()
        self.state = {}      # átvitel útvonala -> {"Status": ..., "Transferred": ...}

    @pyqtSlot(QDBusMessage)
    def changed(self, message):
        interface, values = message.arguments()[:2]
        if interface == SERVICE + ".Transfer1":
            self.state.setdefault(message.path(), {}).update(values)


class SendJob(Job):
    """A sources fájljait küldi a dest MAC-című eszközre."""

    def run(self):
        bus = QDBusConnection.sessionBus()
        session = None
        try:
            watcher = _Watcher()
            bus.connect(SERVICE, "", PROPERTIES, "PropertiesChanged", watcher.changed)
            sizes = [os.path.getsize(p) for p in self.sources]
            self._total = max(1, sum(sizes))
            self.progress.emit(0, "Csatlakozás a telefonhoz…")
            session = self._call(bus, "/org/bluez/obex", SERVICE + ".Client1", "CreateSession",
                                 self.dest, {"Target": "opp"})[0]
            session = getattr(session, "path", lambda: session)()
            for path, size in zip(self.sources, sizes):
                self._send(bus, watcher, session, path, size)
        except Cancelled:
            self._errors.append("Megszakítva.")
        except Exception as e:      # a felületnek mindig szólni kell
            self._errors.append(str(e))
        finally:
            if session:
                try:
                    self._call(bus, "/org/bluez/obex", SERVICE + ".Client1", "RemoveSession",
                               QDBusObjectPath(session))
                except OSError:
                    pass
        self.done.emit("\n".join(self._errors[:8]))

    @staticmethod
    def _call(bus, path, interface, method, *args):
        message = QDBusMessage.createMethodCall(SERVICE, path, interface, method)
        message.setArguments(list(args))
        reply = bus.call(message, timeout=40000)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            raise OSError("Bluetooth hiba: " + (reply.errorMessage() or reply.errorName())
                          + "\nBe van kapcsolva a telefonon a Bluetooth?")
        return reply.arguments()

    def _send(self, bus, watcher, session, path, size):
        name = os.path.basename(path)
        self.progress.emit(min(1.0, self._done / self._total), name + " – fogadd el a telefonon")
        transfer = self._call(bus, session, SERVICE + ".ObjectPush1", "SendFile", path)[0]
        transfer = getattr(transfer, "path", lambda: transfer)()
        loop = QEventLoop()
        sent, last = 0, time.monotonic()
        while True:
            loop.processEvents()
            state = watcher.state.get(transfer, {})
            status = state.get("Status")
            if status == "complete":
                break
            if status == "error":
                raise OSError(f"Nem ment át: {name}\n(elutasítottad a telefonon, vagy megszakadt a kapcsolat)")
            now = int(state.get("Transferred", 0))
            if now > sent:
                self._done += now - sent
                sent, last = now, time.monotonic()
                self.progress.emit(min(1.0, self._done / self._total), name)
            if self._cancel or time.monotonic() - last > 90:
                try:
                    self._call(bus, transfer, SERVICE + ".Transfer1", "Cancel")
                except OSError:
                    pass
                if self._cancel:
                    raise Cancelled
                raise OSError("A telefon nem válaszol: " + name)
            time.sleep(0.05)
        self._done += size - sent
