#!/usr/bin/env python3
"""Cyber Commander: kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel."""
import json
import os
import stat
import subprocess
import sys
import tempfile

from PyQt6.QtCore import QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickTextDocument

import archive
from fileops import Job
from fsmodel import PanelModel, kind_of, looks_like_text
from highlight import Highlighter
from sysinfo import SysInfo

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                      "cyber-commander", "state.json")
MAX_TEXT = 3 * 1024 * 1024
MAX_OPEN = 1024 * 1024 * 1024      # ennél nagyobbat nem csomagolunk ki megnézni


class Backend(QObject):
    jobProgress = pyqtSignal(float, str)
    jobConflict = pyqtSignal(str)
    jobDone = pyqtSignal(str)
    busyChanged = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._job = None
        self._highlighter = None
        self._temp = None            # az archívumból megnyitott fájlok helye
        self._opened = {}            # (archívum, mtime, név) -> ideiglenes fájl
        self._origin = {}            # ideiglenes fájl -> (archívum, név)

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self):
        return self._job is not None

    @pyqtProperty(str, constant=True)
    def home(self):
        return os.path.expanduser("~")

    # --- fájlműveletek ---
    @pyqtSlot(str, "QStringList", str, str)
    def start(self, op, sources, dest, new_name):
        if self._job or not sources:
            return
        dest = os.path.expanduser(dest)
        dest = dest.rstrip("/") or dest
        virtual = (op in ("pack", "unpack") or any(archive.inside(p) for p in sources)
                   or bool(dest and archive.split(dest)))
        job = archive.ArchiveJob if virtual else Job
        self._job = job(op, list(sources), dest, new_name, self)
        self._job.progress.connect(self.jobProgress)
        self._job.conflict.connect(self.jobConflict)
        self._job.done.connect(self._finished)
        self.busyChanged.emit()
        self._job.start()

    def _finished(self, error):
        self._job.wait()
        self._job = None
        self.busyChanged.emit()
        self.jobDone.emit(error)

    @pyqtSlot()
    def cancel(self):
        if self._job:
            self._job.cancel()

    @pyqtSlot(str, bool)
    def resolve(self, choice, for_all):
        if self._job:
            self._job.resolve(choice, for_all)

    @staticmethod
    def _valid(name):
        return name not in ("", ".", "..") and "/" not in name and "\0" not in name

    @pyqtSlot(str, str, result=str)
    def rename(self, path, name):
        if not self._valid(name):
            return "Érvénytelen név."
        if archive.inside(path):
            try:
                archive.rename(path, name)
            except OSError as e:
                return e.strerror or str(e)
            return ""
        target = os.path.join(os.path.dirname(path), name)
        if target == path:
            return ""
        try:
            if os.path.lexists(target) and not os.path.samestat(os.lstat(path), os.lstat(target)):
                return "Már van ilyen nevű elem."
            os.rename(path, target)
        except OSError as e:
            return e.strerror or str(e)
        return ""

    @pyqtSlot(str, str, bool, result=str)
    def create(self, folder, name, is_dir):
        if not self._valid(name):
            return "Érvénytelen név."
        path = os.path.join(folder, name)
        if archive.split(folder):
            try:
                archive.create(folder, name, is_dir)
            except OSError as e:
                return e.strerror or str(e)
            return ""
        try:
            if is_dir:
                os.mkdir(path)
            else:
                open(path, "x").close()
        except FileExistsError:
            return "Már van ilyen nevű elem."
        except OSError as e:
            return e.strerror or str(e)
        return ""

    # --- archívumok ---
    @pyqtSlot(str, result=bool)
    def isVirtual(self, path):
        return archive.inside(path) is not None

    @pyqtSlot(str, result=bool)
    def browsable(self, path):
        return os.path.isfile(path) and archive.format_of(path) is not None

    @pyqtSlot(str, result=str)
    def realPath(self, path):
        """Rendes fájlnál önmaga; archívumban lévőnél az ideiglenesen kicsomagolt példány."""
        found = archive.inside(path)
        if not found:
            return path
        arc, name = found
        try:
            key = (arc, os.stat(arc).st_mtime_ns, name)
            if key not in self._opened or not os.path.exists(self._opened[key]):
                entry = archive.index(arc).get(name)
                if not entry or entry.is_dir or entry.size > MAX_OPEN:
                    return ""
                if not self._temp:
                    self._temp = tempfile.TemporaryDirectory(prefix="cyber-arc-")
                folder = tempfile.mkdtemp(dir=self._temp.name)
                self._opened[key] = archive.extract(arc, [name], folder)[0]
                self._origin[self._opened[key]] = found
            return self._opened[key]
        except OSError:
            return ""

    def cleanup(self):
        if self._temp:
            self._temp.cleanup()
            self._temp = None

    # --- nézők ---
    @pyqtSlot(str, result=str)
    def kindOf(self, path):
        """dir / image / video / audio / text / archive / other"""
        if os.path.isdir(path):
            return "dir"
        if archive.inside(path):
            entry = archive.entry(path)
            if not entry:
                return "other"
            if entry.is_dir:
                return "dir"
            kind = kind_of(os.path.basename(path), False)
            if kind == "other" and entry.size <= MAX_TEXT and looks_like_text(self.realPath(path)):
                return "text"
            return kind
        if not os.path.isfile(path):
            return "other"
        kind = kind_of(os.path.basename(path), False)
        if path.lower().endswith(".ts") and looks_like_text(path):
            return "text"
        if kind == "other" and looks_like_text(path):
            return "text"
        return kind

    @pyqtSlot(str, result=QUrl)
    def url(self, path):
        return QUrl.fromLocalFile(path)

    @pyqtSlot(str, result="QVariantMap")
    def readText(self, path):
        try:
            if not stat.S_ISREG(os.stat(path).st_mode):
                return {"error": "Ez nem rendes fájl."}
            if os.path.getsize(path) > MAX_TEXT:
                return {"error": "Túl nagy a beépített szerkesztőhöz (3 MB felett)."}
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as e:
            return {"error": e.strerror or str(e)}
        if b"\0" in raw:
            return {"error": "Ez bináris fájl, nem szöveg."}
        encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            encoding = "cp1250"
            try:
                text = raw.decode(encoding)
            except UnicodeDecodeError:
                return {"error": "Ismeretlen karakterkódolás."}
        eol = "\r\n" if "\r\n" in text else "\n"
        return {"error": "", "text": text.replace("\r\n", "\n"), "eol": eol, "encoding": encoding,
                "readonly": not os.access(path, os.W_OK)
                or path in self._origin and not archive.editable(self._origin[path][0])}

    @pyqtSlot(str, str, str, str, result=str)
    def saveText(self, path, text, eol, encoding):
        real = os.path.realpath(path)
        tmp = None
        try:
            data = text.replace("\u2029", "\n").replace("\n", eol).encode(encoding)
            mode = stat.S_IMODE(os.stat(real).st_mode)
            fd, tmp = tempfile.mkstemp(prefix=".cyber-", dir=os.path.dirname(real))
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, mode)
            os.replace(tmp, real)
            if path in self._origin:        # archívumból nyitottuk: vissza is írjuk
                arc, name = self._origin[path]
                archive.rewrite(arc, add=[(name, real)])
        except UnicodeEncodeError:
            return f"Van benne olyan karakter, ami {encoding} kódolásban nem menthető."
        except OSError as e:
            return e.strerror or str(e)
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        return ""

    @pyqtSlot(QQuickTextDocument, str)
    def highlight(self, document, path):
        if self._highlighter:
            self._highlighter.setDocument(None)
        self._highlighter = Highlighter(document.textDocument(), path)

    @pyqtSlot(str)
    def openExternal(self, path):
        path = self.realPath(path)
        if not path:
            return
        subprocess.Popen(["xdg-open", path], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @pyqtSlot(str)
    def copyText(self, text):
        QGuiApplication.clipboard().setText(text)

    @pyqtSlot(result="QVariantList")
    def places(self):
        home = self.home
        found = [("Saját", home)]
        try:
            with open(os.path.expanduser("~/.config/user-dirs.dirs"), encoding="utf-8") as f:
                for line in f:
                    key, _, value = line.strip().partition("=")
                    path = value.strip('"').replace("$HOME", home)
                    if key.split("_")[0] == "XDG" and path != home and os.path.isdir(path):
                        if key.split("_")[1] in ("DESKTOP", "DOWNLOAD", "DOCUMENTS", "PICTURES", "VIDEOS", "MUSIC"):
                            found.append((os.path.basename(path), path))
        except OSError:
            pass
        media = os.path.join("/run/media", os.environ.get("USER", ""))
        if os.path.isdir(media):
            found += [("⏏ " + n, os.path.join(media, n)) for n in sorted(os.listdir(media))]
        found.append(("/", "/"))
        return [{"name": n, "path": p} for n, p in found]


def load_state():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def build(args):
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    app.setApplicationName("cyber-commander")
    app.setApplicationDisplayName("Cyber Commander")
    app.setDesktopFileName("cyber-commander")
    app.setWindowIcon(QIcon(os.path.join(HERE, "cyber-commander.svg")))
    state = load_state()
    panels = []
    for n, key in enumerate(("left", "right")):
        saved = state.get(key, {})
        path = args[n] if n < len(args) else saved.get("path", os.path.expanduser("~"))
        model = PanelModel(path)
        model.restore(saved)
        panels.append(model)
    backend = Backend()
    engine = QQmlApplicationEngine()
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("sysinfo", SysInfo(backend))
    ctx.setContextProperty("leftModel", panels[0])
    ctx.setContextProperty("rightModel", panels[1])
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "ui", "Main.qml")))
    return app, engine, backend, panels


def main():
    app, engine, backend, panels = build(sys.argv[1:])
    if not engine.rootObjects():
        return 1
    code = app.exec()
    backend.cancel()
    if backend._job:
        backend._job.wait()
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump({"left": panels[0].state(), "right": panels[1].state()}, f)
    except OSError:
        pass
    del engine
    backend.cleanup()
    return code


if __name__ == "__main__":
    sys.exit(main())
