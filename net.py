"""Hálózati mappák (SFTP, FTP, SMB, WebDAV) a rendszer `gio mount` parancsán keresztül."""
import json
import os
import re

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal, pyqtSlot


class Network(QObject):
    prompt = pyqtSignal(str, bool)          # (kérdés, jelszó-e)
    connected = pyqtSignal(str)             # a csatolt mappa helyi útvonala
    failed = pyqtSignal(str)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self._store = store
        self._process = None
        self._buffer = self._all = ""
        try:
            with open(store, encoding="utf-8") as f:
                self._servers = [s for s in json.load(f) if isinstance(s, str)]
        except (OSError, ValueError, TypeError):
            self._servers = []

    @pyqtSlot(result="QStringList")
    def servers(self):
        return self._servers

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self._store), exist_ok=True)
            with open(self._store, "w", encoding="utf-8") as f:
                json.dump(self._servers, f)
        except OSError:
            pass

    @pyqtSlot(str)
    def forget(self, uri):
        if uri in self._servers:
            self._servers.remove(uri)
            self._save()

    def _run(self, args, finished, plain=False):
        p = QProcess(self)
        if plain:       # a gép által olvasott kimenet ne legyen lefordítva
            env = QProcessEnvironment.systemEnvironment()
            env.insert("LC_ALL", "C.UTF-8")
            p.setProcessEnvironment(env)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.finished.connect(lambda code, _: finished(p, code))
        p.errorOccurred.connect(lambda e: e == QProcess.ProcessError.FailedToStart
                                and self.failed.emit("Nem indult el a gio parancs."))
        p.start("gio", args)
        return p

    @pyqtSlot(str)
    def connectTo(self, uri):
        uri = uri.strip()
        if "://" not in uri:
            uri = "sftp://" + uri
        if re.match(r"[a-z]+://[^/@]*:[^/@]*@", uri):
            self.failed.emit("Jelszót ne írj a címbe, rákérdezek, ha kell.")
            return
        self.cancel()
        self._buffer = self._all = ""
        self._uri = uri
        self._process = self._run(["mount", uri], self._mounted)
        self._process.readyReadStandardOutput.connect(self._read)

    def _read(self):
        chunk = bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        self._buffer += chunk
        self._all += chunk
        # a kérdés sortörés nélkül, ": " végén áll meg
        if self._buffer.endswith(": "):
            text = self._buffer.strip()
            self._buffer = ""
            # jelszónak vesszük, hacsak nem egyértelműen mást kérdez
            plain = re.search(r"user|felhaszn|domain|tartom|choice|választ", text.splitlines()[-1], re.I)
            self.prompt.emit(text, not plain)

    @pyqtSlot(str)
    def answer(self, text):
        if self._process:
            self._process.write((text + "\n").encode())

    @pyqtSlot()
    def cancel(self):
        p, self._process = self._process, None
        if p and p.state() != QProcess.ProcessState.NotRunning:
            p.kill()
            p.waitForFinished(1000)

    def _mounted(self, p, code):
        if p is not self._process:
            return                      # megszakították
        self._all += bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
        # hiba esetén is megnézzük: lehet, hogy már csatolva volt
        self._process = self._run(["info", self._uri], self._located, plain=True)

    def _located(self, p, code):
        if p is not self._process:
            return
        self._process = None
        out = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
        found = re.search(r"^local path: (.+)$", out, re.M)
        if code or not found:
            lines = self._all.strip().splitlines()
            self.failed.emit(lines[-1] if lines else
                             "Nem találom a csatolt mappát (fut a gvfsd-fuse?).")
            return
        if self._uri not in self._servers:
            self._servers.append(self._uri)
            self._save()
        self.connected.emit(found[1])

    @pyqtSlot(str)
    def disconnectFrom(self, uri):
        self._run(["mount", "-u", uri], lambda p, code: code and self.failed.emit(
            "Nem tudom leválasztani: " + bytes(p.readAllStandardOutput()).decode("utf-8", "replace").strip()))
