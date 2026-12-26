#!/usr/bin/env python3
"""Cyber Commander: kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel."""
import grp
import json
import os
import pwd
import stat
import subprocess
import sys
import tempfile
import time

from PyQt6.QtCore import QMimeData, QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickTextDocument

import archive
import bluetooth
import compare
import renamer
from fileops import Job
from fsmodel import PanelModel, human, kind_of, looks_like_text
from highlight import Highlighter
from net import Network
from search import SearchJob
from vm import Machines

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                      "cyber-commander", "state.json")
UI_CONFIG = os.path.join(os.path.dirname(CONFIG), "ui.json")
FAVORITES = os.path.join(os.path.dirname(CONFIG), "favorites.json")
GNOME_COPY = "x-special/gnome-copied-files"
BUSY_ARCHIVE = "Várd meg, amíg a háttérművelet végez, utána nyúlj az archívumhoz."
MAX_TEXT = 3 * 1024 * 1024
MAX_OPEN = 1024 * 1024 * 1024      # ennél nagyobbat nem csomagolunk ki megnézni


class Backend(QObject):
    jobProgress = pyqtSignal(float, str)
    jobConflict = pyqtSignal(str)
    jobDone = pyqtSignal(str)
    busyChanged = pyqtSignal()
    classicChanged = pyqtSignal()
    placesChanged = pyqtSignal()
    searchFound = pyqtSignal("QVariantList")
    searchDone = pyqtSignal(str)
    queueChanged = pyqtSignal()
    compareDone = pyqtSignal("QVariantList", str)

    def __init__(self):
        super().__init__()
        self._job = None
        self._queue = []              # várakozó fájlműveletek
        self._compare = None
        self._compares = 0
        try:
            with open(UI_CONFIG, encoding="utf-8") as f:
                self._classic = bool(json.load(f).get("classic"))
        except (OSError, ValueError, AttributeError):
            self._classic = False
        try:
            with open(FAVORITES, encoding="utf-8") as f:
                self._favorites = [p for p in json.load(f) if isinstance(p, str)]
        except (OSError, ValueError, TypeError):
            self._favorites = []
        self._highlighter = None
        self._search = None
        self._searches = 0
        self._running = set()         # leállított, de még futó keresések
        self._temp = None            # az archívumból megnyitott fájlok helye
        self._opened = {}            # (archívum, mtime, név) -> ideiglenes fájl
        self._origin = {}            # ideiglenes fájl -> (archívum, név)

    @pyqtProperty(bool, notify=classicChanged)
    def classic(self):
        return self._classic

    @pyqtSlot()
    def toggleClassic(self):
        self._classic = not self._classic
        try:
            os.makedirs(os.path.dirname(UI_CONFIG), exist_ok=True)
            with open(UI_CONFIG, "w", encoding="utf-8") as f:
                json.dump({"classic": self._classic}, f)
        except OSError:
            pass
        self.classicChanged.emit()

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self):
        return self._job is not None

    @pyqtProperty(str, constant=True)
    def home(self):
        return os.path.expanduser("~")

    # --- fájlműveletek (egymás után, a háttérben) ---
    @pyqtProperty(int, notify=queueChanged)
    def waiting(self):
        return len(self._queue)

    @pyqtSlot(str, "QStringList", str, str)
    def start(self, op, sources, dest, new_name):
        if not sources:
            return
        dest = os.path.expanduser(dest)
        dest = dest.rstrip("/") or dest
        virtual = (op in ("pack", "unpack") or any(archive.inside(p) for p in sources)
                   or bool(dest and archive.split(dest)))
        job = archive.ArchiveJob if virtual else Job
        self._enqueue(job(op, list(sources), dest, new_name, self))

    @pyqtSlot("QVariantList")
    def sync(self, pairs):
        job = Job("sync", [p[0] for p in pairs], "", "", self)
        job.pairs = [(p[0], p[1]) for p in pairs]
        if job.pairs:
            self._enqueue(job)

    def _enqueue(self, job):
        self._queue.append(job)
        self.queueChanged.emit()
        if not self._job:
            self._next()

    def _next(self):
        self._job = self._queue.pop(0) if self._queue else None
        self.queueChanged.emit()
        self.busyChanged.emit()
        if self._job:
            self._job.progress.connect(self.jobProgress)
            self._job.conflict.connect(self.jobConflict)
            self._job.done.connect(self._finished)
            self._job.start()

    def _finished(self, error):
        self._job.wait()
        self._next()
        self.jobDone.emit(error)

    @pyqtSlot()
    def cancel(self):
        if self._job:
            self._job.cancel()

    @pyqtSlot()
    def cancelAll(self):
        self._queue.clear()
        self.queueChanged.emit()
        self.cancel()

    @pyqtSlot(result="QVariantMap")
    def conflictInfo(self):
        """A felülírás-kérdéshez: a két fájl mérete és dátuma."""
        source, target = self._job.conflict_paths if self._job else ("", "")
        out = {"target": target, "text": target}
        lines = [target]
        stats = []
        for label, path in (("Meglévő", target), ("Új", source)):
            try:
                st = os.lstat(path)
            except (OSError, ValueError):
                continue
            stats.append(st)
            lines.append(f"{label}: {human(st.st_size)} · "
                         + time.strftime("%Y.%m.%d %H:%M:%S", time.localtime(st.st_mtime)))
        if len(stats) == 2:
            old, new = stats
            age = "az új frissebb" if new.st_mtime > old.st_mtime + 1 else \
                  "a meglévő frissebb" if old.st_mtime > new.st_mtime + 1 else "egyidősek"
            size = "az új nagyobb" if new.st_size > old.st_size else \
                   "a meglévő nagyobb" if old.st_size > new.st_size else "egyforma méretűek"
            lines.append(f"→ {age}, {size}")
        out["text"] = "\n".join(lines)
        out["detailed"] = len(stats) == 2
        return out

    # --- Bluetooth ---
    @pyqtSlot(result="QVariantList")
    def bluetoothDevices(self):
        return bluetooth.devices()

    @pyqtSlot("QStringList", str, result=str)
    def sendBluetooth(self, paths, mac):
        real = [self.realPath(p) for p in paths]
        if any(os.path.isdir(p) for p in paths) or not all(p and os.path.isfile(p) for p in real):
            return "Bluetoothon csak fájlt lehet küldeni. Mappát előbb csomagolj be (Alt+F5)."
        self._enqueue(bluetooth.SendJob("bluetooth", real, mac, "", self))
        return ""

    # --- összehasonlítás ---
    @pyqtSlot(str, str, bool, bool, result=str)
    def compareFolders(self, left, right, content, hidden):
        if not (os.path.isdir(left) and os.path.isdir(right)):
            return "Csak rendes mappákat tudok összehasonlítani (archívumot nem)."
        a, b = os.path.realpath(left), os.path.realpath(right)
        if a == b or a.startswith(b.rstrip("/") + "/") or b.startswith(a.rstrip("/") + "/"):
            return "A két oldalon két külön mappa legyen (ne egymásban)."
        self.stopCompare()
        self._compares += 1
        job = compare.CompareJob(self._compares, left, right, content, hidden, self)
        job.done.connect(self._compared)
        self._compare = job
        self._running.add(job)
        job.finished.connect(lambda: self._running.discard(job))
        job.start()
        return ""

    def _compared(self, number, rows, note):
        if number == self._compares:
            self._compare = None
            self.compareDone.emit(rows, note)

    @pyqtSlot()
    def stopCompare(self):
        if self._compare:
            self._compare.stop = True

    @pyqtSlot(str, str, result="QVariantMap")
    def diffFiles(self, a, b):
        a, b = self.realPath(a), self.realPath(b)
        return compare.diff_files(a, b)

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
            if self._job:
                return BUSY_ARCHIVE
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
            if self._job:
                return BUSY_ARCHIVE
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

    # --- kedvencek ---
    @pyqtSlot(str)
    def toggleFavorite(self, path):
        if path in self._favorites:
            self._favorites.remove(path)
        elif os.path.isdir(path):
            self._favorites.append(path)
        else:
            return
        try:
            os.makedirs(os.path.dirname(FAVORITES), exist_ok=True)
            with open(FAVORITES, "w", encoding="utf-8") as f:
                json.dump(self._favorites, f)
        except OSError:
            pass
        self.placesChanged.emit()

    @pyqtSlot(str, result=bool)
    def isFavorite(self, path):
        return path in self._favorites

    # --- vágólap ---
    @pyqtSlot("QStringList", bool)
    def clip(self, paths, cut):
        if not paths:
            return
        urls = [QUrl.fromLocalFile(p) for p in paths]
        data = QMimeData()
        data.setUrls(urls)
        data.setText("\n".join(paths))
        # a Nemo/Nautilus és a KDE így tudja, hogy másolás vagy kivágás
        lines = ["cut" if cut else "copy"] + [bytes(u.toEncoded()).decode() for u in urls]
        data.setData(GNOME_COPY, "\n".join(lines).encode())
        data.setData("application/x-kde-cutselection", b"1" if cut else b"0")
        QGuiApplication.clipboard().setMimeData(data)

    @pyqtSlot(result=bool)
    def canPaste(self):
        data = QGuiApplication.clipboard().mimeData()
        return bool(data and data.hasUrls())

    @pyqtSlot(str, result=str)
    def paste(self, folder):
        data = QGuiApplication.clipboard().mimeData()
        paths = [u.toLocalFile() for u in data.urls() if u.isLocalFile()] if data else []
        if not paths:
            return "Nincs fájl a vágólapon."
        cut = (bytes(data.data(GNOME_COPY)).startswith(b"cut")
               or bytes(data.data("application/x-kde-cutselection")) == b"1")
        missing = [p for p in paths if not os.path.lexists(p) and not archive.inside(p)]
        if missing:
            return "Már nincs meg: " + missing[0]
        if cut and any(archive.inside(p) for p in paths):
            return "Archívumból kivágni nem tudok, csak másolni."
        self.start("move" if cut else "copy", paths, folder, "")
        if cut:
            QGuiApplication.clipboard().clear()
        return ""

    # --- tulajdonságok ---
    @pyqtSlot(str, result="QVariantMap")
    def properties(self, path):
        try:
            st = os.lstat(path)
        except OSError as e:
            return {"error": e.strerror or str(e)}

        def name(lookup, number):
            try:
                return lookup(number)[0]
            except KeyError:
                return str(number)
        link = stat.S_ISLNK(st.st_mode)
        lines = ["Hely: " + os.path.dirname(path),
                 "Típus: " + ("link → " + os.readlink(path) if link else
                              "mappa" if stat.S_ISDIR(st.st_mode) else "fájl")]
        if not stat.S_ISDIR(st.st_mode):
            lines.append(f"Méret: {human(st.st_size)} ({st.st_size} bájt)")
        lines += ["Módosítva: " + time.strftime("%Y.%m.%d %H:%M:%S", time.localtime(st.st_mtime)),
                  f"Tulajdonos: {name(pwd.getpwuid, st.st_uid)} : {name(grp.getgrgid, st.st_gid)}",
                  "Jogok: " + stat.filemode(st.st_mode)]
        return {"error": "", "text": "\n".join(lines), "mode": f"{stat.S_IMODE(st.st_mode):o}",
                "editable": not link and st.st_uid == os.getuid()}

    @pyqtSlot(str, str, result=str)
    def chmod(self, path, mode):
        if not 3 <= len(mode) <= 4 or any(c not in "01234567" for c in mode):
            return "A jogokat 3-4 számjeggyel add meg (pl. 644 vagy 755)."
        try:
            os.chmod(path, int(mode, 8))
        except OSError as e:
            return e.strerror or str(e)
        return ""

    # --- keresés ---
    @pyqtSlot(str, str, str, bool, result=str)
    def search(self, root, pattern, text, hidden):
        root = os.path.expanduser(root.strip())
        if not os.path.isdir(root):
            return "Nincs ilyen mappa (archívumban nem tudok keresni)."
        self.stopSearch()
        self._searches += 1
        job = SearchJob(self._searches, os.path.abspath(root), pattern, text, hidden, self)
        job.found.connect(self._search_found)
        job.done.connect(self._search_done)
        job.finished.connect(lambda: self._running.discard(job))
        self._search = job
        self._running.add(job)
        job.start()
        return ""

    def _search_found(self, number, batch):
        if number == self._searches:
            self.searchFound.emit(batch)

    def _search_done(self, number, note):
        if number == self._searches:
            self._search = None
            self.searchDone.emit(note)

    @pyqtSlot()
    def stopSearch(self):
        if self._search:
            self._search.stop = True

    def wait_search(self):
        self.stopSearch()
        self.stopCompare()
        for job in list(self._running):
            job.wait()

    # --- csoportos átnevezés ---
    @pyqtSlot("QStringList", "QVariantMap", result="QVariantList")
    def renamePlan(self, paths, options):
        return renamer.plan(list(paths), options)

    @pyqtSlot("QStringList", "QVariantMap", result=str)
    def renameMany(self, paths, options):
        return renamer.apply(renamer.plan(list(paths), options))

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
            if path in self._origin and self._job:
                return BUSY_ARCHIVE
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
        self._highlighter = Highlighter(document.textDocument(), path, self._classic)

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
        gvfs = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), "gvfs")
        try:
            for n in sorted(os.listdir(gvfs)):
                kind, _, rest = n.partition(":")
                label = dict(p.partition("=")[::2] for p in rest.split(","))
                found.append(("🖧 " + (label.get("host") or label.get("server") or kind), os.path.join(gvfs, n)))
        except OSError:
            pass
        media = os.path.join("/run/media", os.environ.get("USER", ""))
        if os.path.isdir(media):
            found += [("⏏ " + n, os.path.join(media, n)) for n in sorted(os.listdir(media))]
        found.append(("/", "/"))
        found += [("★ " + (os.path.basename(p) or "/"), p) for p in self._favorites if os.path.isdir(p)]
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
    network = Network(os.path.join(os.path.dirname(CONFIG), "servers.json"), backend)
    ctx.setContextProperty("network", network)
    ctx.setContextProperty("machines", Machines(backend))
    ctx.setContextProperty("leftModel", panels[0])
    ctx.setContextProperty("rightModel", panels[1])
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "ui", "Main.qml")))
    return app, engine, backend, panels


def main():
    app, engine, backend, panels = build(sys.argv[1:])
    if not engine.rootObjects():
        return 1
    code = app.exec()
    backend.wait_search()
    backend.cancelAll()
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
