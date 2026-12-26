"""Panel fájllista-modell."""
import fnmatch
import os
import re
import stat
import threading
import time

from PyQt6.QtCore import (QAbstractListModel, QFileSystemWatcher, QModelIndex, Qt,
                          QTimer, pyqtProperty, pyqtSignal, pyqtSlot)

import archive

IMAGE = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "ico", "tif", "tiff", "avif"}
VIDEO = {"mp4", "mkv", "webm", "avi", "mov", "m4v", "wmv", "flv", "mpg", "mpeg", "ts", "ogv", "3gp"}
AUDIO = {"mp3", "flac", "ogg", "opus", "wav", "m4a", "aac", "wma"}
TEXT = {"txt", "md", "log", "ini", "cfg", "conf", "json", "jsonc", "toml", "yaml", "yml", "xml",
        "html", "htm", "css", "js", "mjs", "ts", "tsx", "py", "sh", "bash", "zsh", "fish", "lua",
        "java", "kt", "c", "h", "cpp", "hpp", "rs", "go", "qml", "glsl", "fsh", "vsh", "csv",
        "properties", "gradle", "desktop", "service", "srt", "nfo", "mcmeta", "lang", "sql", "php"}
ARCHIVE = {"zip", "7z", "rar", "tar", "gz", "xz", "zst", "bz2", "jar", "tgz", "txz", "tbz2",
           "cbz", "mcpack", "mcaddon", "mrpack"}


def looks_like_text(path):
    try:
        st = os.stat(path)
        if not stat.S_ISREG(st.st_mode):
            return False
        with open(path, "rb") as f:
            return b"\0" not in f.read(4096)
    except OSError:
        return False


def kind_of(name, is_dir):
    if is_dir:
        return "dir"
    ext = os.path.splitext(name)[1][1:].lower()
    # a .ts lehet TypeScript vagy MPEG-TS: a tartalom dönt (lásd kindOfPath)
    for kind, group in (("image", IMAGE), ("video", VIDEO), ("audio", AUDIO),
                        ("text", TEXT), ("archive", ARCHIVE)):
        if ext in group:
            return kind
    return "other"


def is_folder(path):
    """Mappa, vagy archívum / archívumon belüli mappa."""
    if os.path.isdir(path):
        return True
    found = archive.split(path)
    if not found:
        return False
    try:
        entries = archive.index(found[0])
    except OSError:
        return False
    return not found[1] or found[1] in entries and entries[found[1]].is_dir


def human(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def natural(s):
    return [(0, int(p), "") if p.isdecimal() else (1, 0, p) for p in re.split(r"(\d+)", s.casefold()) if p]


ROLES = ["name", "path", "isDir", "kind", "ext", "sizeText", "dateText", "marked", "isLink"]


class PanelModel(QAbstractListModel):
    pathChanged = pyqtSignal()
    infoChanged = pyqtSignal()
    sortChanged = pyqtSignal()
    reloaded = pyqtSignal(int)  # ide álljon a kurzor
    cursorNameRequested = pyqtSignal()
    tabsChanged = pyqtSignal()
    sized = pyqtSignal(str, "qint64")     # egy mappa mérete elkészült (háttérszálról)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self._path = ""
        self._items = []
        self._hidden = False
        self._sort = "name"
        self._desc = False
        self._filter = ""
        self._error = ""
        self._cursor_name = ""
        self._sizes = {}                  # mappa útvonala -> kiszámolt méret
        self._tabs = [""]                 # fülek mappái; az aktuális együtt mozog a panellel
        self._cursors = [""]              # fülenként a kurzor alatti név
        self._tab = 0
        self._history = [([], [])]        # fülenként (vissza, előre)
        self._replaying = False           # fülváltás / előzmény-lépés közben nem jegyzünk fel
        self.sized.connect(self._on_sized)
        self._watcher = QFileSystemWatcher(self)
        self._timer = QTimer(self, singleShot=True, interval=250)
        self._timer.timeout.connect(self.refresh)
        self._watcher.directoryChanged.connect(lambda _: self._timer.start())
        self.open(path if is_folder(path) else os.path.expanduser("~"))

    # --- Qt modell ---
    def rowCount(self, parent=QModelIndex()):
        return len(self._items)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: n.encode() for i, n in enumerate(ROLES)}

    def data(self, index, role):
        if not index.isValid():
            return None
        return self._items[index.row()].get(ROLES[role - Qt.ItemDataRole.UserRole])

    # --- tulajdonságok ---
    @pyqtProperty(str, notify=pathChanged)
    def path(self):
        return self._path

    @pyqtProperty(str, notify=infoChanged)
    def error(self):
        return self._error

    @pyqtProperty(str, notify=infoChanged)
    def filter(self):
        return self._filter

    @pyqtProperty(bool, notify=infoChanged)
    def showHidden(self):
        return self._hidden

    @pyqtProperty(str, notify=sortChanged)
    def sortKey(self):
        return self._sort

    @pyqtProperty(bool, notify=sortChanged)
    def sortDesc(self):
        return self._desc

    @pyqtProperty(str, notify=infoChanged)
    def summary(self):
        marked = [i for i in self._items if i["marked"]]
        if marked:
            return f"{len(marked)} kijelölve · {human(sum(i['size'] for i in marked))}"
        real = [i for i in self._items if i["name"] != ".."]
        dirs = sum(i["isDir"] for i in real)
        text = f"{dirs} mappa · {len(real) - dirs} fájl"
        found = archive.split(self._path)
        if found:
            return text + (" · ZIP-ben vagy" if archive.editable(found[0]) else " · archívum, csak olvasható")
        try:
            v = os.statvfs(self._path)
            text += f" · {human(v.f_bavail * v.f_frsize)} szabad"
        except OSError:
            pass
        return text

    # --- műveletek ---
    def _item(self, name, path, is_dir, size, mtime, is_link):
        ext = "" if is_dir else os.path.splitext(name)[1][1:].lower()
        return {
            "name": name, "path": path, "isDir": is_dir,
            "kind": kind_of(name, is_dir), "ext": ext,
            "size": 0 if is_dir else size, "mtime": mtime,
            "sizeText": "mappa" if is_dir else human(size),
            "dateText": time.strftime("%Y.%m.%d %H:%M", time.localtime(mtime)),
            "marked": False, "isLink": is_link,
        }

    def _scan_archive(self, path):
        found = archive.split(path)
        if not found:
            raise FileNotFoundError(2, "Nincs ilyen mappa.")
        return [self._item(name, path + "/" + name, e.is_dir, e.size, e.mtime, False)
                for name, e in archive.children(*found)
                if (self._hidden or not name.startswith("."))
                and (not self._filter or self._filter.casefold() in name.casefold())]

    def _scan_folder(self, path):
        items = []
        with os.scandir(path) as it:
            for e in it:
                if not self._hidden and e.name.startswith("."):
                    continue
                if self._filter and self._filter.casefold() not in e.name.casefold():
                    continue
                try:
                    st = e.stat()
                except OSError:
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                items.append(self._item(e.name, e.path, stat.S_ISDIR(st.st_mode), st.st_size,
                                        st.st_mtime, e.is_symlink()))
        return items

    def _scan(self, path):
        items = self._scan_folder(path) if os.path.isdir(path) else self._scan_archive(path)
        for i in items:
            if i["path"] in self._sizes:
                i["size"] = self._sizes[i["path"]]
                i["sizeText"] = human(i["size"])
        keys = {"name": lambda i: natural(i["name"]),
                "size": lambda i: (i["size"], natural(i["name"])),
                "date": lambda i: i["mtime"],
                "ext": lambda i: (i["ext"], natural(i["name"]))}
        items.sort(key=keys[self._sort], reverse=self._desc)
        items.sort(key=lambda i: not i["isDir"])
        if os.path.dirname(path) != path:
            items.insert(0, {"name": "..", "path": os.path.dirname(path), "isDir": True,
                             "kind": "up", "ext": "", "size": 0, "mtime": 0, "sizeText": "",
                             "dateText": "", "marked": False, "isLink": False})
        return items

    def _load(self, path, cursor_name="", keep_marks=False):
        try:
            items = self._scan(path)
        except OSError as e:
            self._error = e.strerror or str(e)
            self.infoChanged.emit()
            return False
        if keep_marks:
            marks = {i["name"] for i in self._items if i["marked"]}
            for i in items:
                i["marked"] = i["name"] in marks
        if path != self._path and self._path and not self._replaying:
            back, forward = self._history[self._tab]
            back.append(self._path)
            del back[:-100]
            forward.clear()
        self.beginResetModel()
        self._items = items
        changed = path != self._path
        self._path = path
        self._error = ""
        if changed:
            self._sizes = {}
        self.endResetModel()
        if changed:
            if self._watcher.directories():
                self._watcher.removePaths(self._watcher.directories())
            found = archive.split(path)
            self._watcher.addPath(os.path.dirname(found[0]) if found else path)
            self.pathChanged.emit()
            self._tabs[self._tab] = path
            self.tabsChanged.emit()
        self.infoChanged.emit()
        self.reloaded.emit(self.indexOfName(cursor_name))
        return True

    @pyqtSlot(str, result=bool)
    def open(self, path):
        path = os.path.abspath(os.path.expanduser(path.strip()))
        came_from = os.path.basename(self._path) if os.path.dirname(self._path) == path else ""
        self._filter = ""
        return self._load(path, came_from)

    @pyqtSlot()
    def up(self):
        self.open(os.path.dirname(self._path))

    @pyqtSlot()
    def refresh(self):
        self.cursorNameRequested.emit()  # a nézet beírja, hol áll a kurzor
        path = self._path
        while not is_folder(path) and os.path.dirname(path) != path:
            path = os.path.dirname(path)
        self._load(path, self._cursor_name, keep_marks=path == self._path)

    @pyqtSlot(str)
    def rememberCursor(self, name):
        self._cursor_name = name

    @pyqtSlot(str)
    def refreshTo(self, name):
        self._load(self._path, name, keep_marks=True)

    @pyqtSlot(str, result=int)
    def indexOfName(self, name):
        for n, i in enumerate(self._items):
            if i["name"] == name:
                return n
        return 0

    @pyqtSlot(int, result="QVariantMap")
    def get(self, row):
        return dict(self._items[row]) if 0 <= row < len(self._items) else {}

    def _emit_marks(self, first, last):
        self.dataChanged.emit(self.index(first), self.index(last))
        self.infoChanged.emit()

    @pyqtSlot(int)
    def toggleMark(self, row):
        if 0 <= row < len(self._items) and self._items[row]["name"] != "..":
            self._items[row]["marked"] ^= True
            self._emit_marks(row, row)

    @pyqtSlot(int, int)
    def markRange(self, a, b):
        if not self._items:
            return
        for r in range(max(0, min(a, b)), min(len(self._items), max(a, b) + 1)):
            if self._items[r]["name"] != "..":
                self._items[r]["marked"] = True
        self._emit_marks(0, len(self._items) - 1)

    @pyqtSlot(bool)
    def markAll(self, on):
        if not self._items:
            return
        for i in self._items:
            i["marked"] = on and i["name"] != ".."
        self._emit_marks(0, len(self._items) - 1)

    @pyqtSlot(int, result="QStringList")
    def selection(self, cursor):
        """A kijelölt elemek, ha nincs, a kurzor alatti."""
        marked = [i["path"] for i in self._items if i["marked"]]
        if marked:
            return marked
        item = self.get(cursor)
        return [item["path"]] if item and item["name"] != ".." else []

    @pyqtSlot(str)
    def setFilter(self, text):
        self._filter = text
        self._load(self._path)

    @pyqtSlot()
    def toggleHidden(self):
        self.cursorNameRequested.emit()
        self._hidden = not self._hidden
        self._load(self._path, self._cursor_name, keep_marks=True)

    @pyqtSlot(str)
    def sortBy(self, key):
        self.cursorNameRequested.emit()
        self._desc = (not self._desc) if key == self._sort else False
        self._sort = key
        self.sortChanged.emit()
        self._load(self._path, self._cursor_name, keep_marks=True)

    # --- kijelölés minta szerint ---
    @pyqtSlot(str, bool)
    def markPattern(self, pattern, on):
        parts = [p.strip().casefold() for p in pattern.split(";") if p.strip()]
        for i in self._items:
            if not i["isDir"] and any(fnmatch.fnmatchcase(i["name"].casefold(), p) for p in parts):
                i["marked"] = on
        if self._items:
            self._emit_marks(0, len(self._items) - 1)

    @pyqtSlot()
    def invertMarks(self):
        for i in self._items:
            i["marked"] = not i["marked"] and i["name"] != ".."
        if self._items:
            self._emit_marks(0, len(self._items) - 1)

    # --- mappaméret ---
    @pyqtSlot(int)
    def measure(self, row):
        if not 0 <= row < len(self._items):
            return
        item = self._items[row]
        path = item["path"]
        if not item["isDir"] or item["name"] == ".." or not os.path.isdir(path) or os.path.islink(path):
            return
        item["sizeText"] = "…"
        self._emit_marks(row, row)

        def work():
            total, stack = 0, [path]
            while stack:
                try:
                    with os.scandir(stack.pop()) as it:
                        for e in it:
                            try:
                                if e.is_dir(follow_symlinks=False):
                                    stack.append(e.path)
                                else:
                                    total += e.stat(follow_symlinks=False).st_size
                            except OSError:
                                pass
                except OSError:
                    pass
            try:
                self.sized.emit(path, total)
            except RuntimeError:
                pass            # közben bezárták a programot
        threading.Thread(target=work, daemon=True).start()

    def _on_sized(self, path, size):
        if os.path.dirname(path) != self._path:
            return
        self._sizes[path] = size
        for row, i in enumerate(self._items):
            if i["path"] == path:
                i["size"], i["sizeText"] = size, human(size)
                self._emit_marks(row, row)

    # --- előzmény ---
    def _go(self, source, target):
        while source:
            path = source.pop()
            if not is_folder(path):
                continue
            here = self._path
            came_from = os.path.basename(here) if os.path.dirname(here) == path else ""
            self._filter = ""
            self._replaying = True
            ok = self._load(path, came_from)
            self._replaying = False
            if ok:
                target.append(here)
            return

    @pyqtSlot()
    def back(self):
        self._go(*self._history[self._tab])

    @pyqtSlot()
    def forward(self):
        self._go(*self._history[self._tab][::-1])

    @pyqtSlot("QStringList")
    def markPaths(self, paths):
        for i in self._items:
            i["marked"] = i["path"] in paths
        if self._items:
            self._emit_marks(0, len(self._items) - 1)

    # --- fülek ---
    @pyqtProperty("QStringList", notify=tabsChanged)
    def tabs(self):
        return list(self._tabs)

    @pyqtProperty(int, notify=tabsChanged)
    def tab(self):
        return self._tab

    def _remember(self):
        self.cursorNameRequested.emit()
        self._cursors[self._tab] = self._cursor_name

    def _show_tab(self, index):
        self._tab = index
        self._filter = ""
        path, cursor = self._tabs[index], self._cursors[index]
        while not is_folder(path) and os.path.dirname(path) != path:
            path = os.path.dirname(path)
        self._replaying = True
        self._load(path, cursor)
        self._replaying = False
        self.tabsChanged.emit()

    @pyqtSlot()
    def newTab(self):
        self._remember()
        self._tabs.insert(self._tab + 1, self._path)
        self._cursors.insert(self._tab + 1, self._cursor_name)
        self._history.insert(self._tab + 1, ([], []))
        self._tab += 1
        self.tabsChanged.emit()

    @pyqtSlot(int)
    def selectTab(self, index):
        if 0 <= index < len(self._tabs) and index != self._tab:
            self._remember()
            self._show_tab(index)

    @pyqtSlot(int)
    def stepTab(self, direction):
        self.selectTab((self._tab + direction) % len(self._tabs))

    @pyqtSlot(int)
    def closeTab(self, index):
        if len(self._tabs) < 2 or not 0 <= index < len(self._tabs):
            return
        self._remember()
        current = index == self._tab
        del self._tabs[index], self._cursors[index], self._history[index]
        if index < self._tab:
            self._tab -= 1
        if current:
            self._show_tab(min(index, len(self._tabs) - 1))
        else:
            self.tabsChanged.emit()

    def state(self):
        return {"path": self._path, "hidden": self._hidden, "sort": self._sort, "desc": self._desc,
                "tabs": self._tabs, "tab": self._tab}

    def restore(self, s):
        self._hidden = bool(s.get("hidden"))
        self._sort = s.get("sort") if s.get("sort") in ("name", "size", "date", "ext") else "name"
        self._desc = bool(s.get("desc"))
        tabs, tab = s.get("tabs"), s.get("tab")
        if isinstance(tabs, list) and tabs and all(isinstance(t, str) for t in tabs):
            # a mostani mappa (pl. parancssorból) az aktív fülre kerül
            self._tab = tab if isinstance(tab, int) and 0 <= tab < len(tabs) else 0
            self._tabs = list(tabs)
            self._tabs[self._tab] = self._path
            self._cursors = [""] * len(tabs)
            self._history = [([], []) for _ in tabs]
            self.tabsChanged.emit()
        self._load(self._path)
