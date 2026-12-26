"""Fájlkeresés háttérszálon: név (és igény szerint tartalom) alapján."""
import fnmatch
import os
import stat

from PyQt6.QtCore import QThread, pyqtSignal

LIMIT = 5000
CHUNK = 1024 * 1024


def name_matcher(pattern):
    """„*.jpg;*.png” mintalista; helyettesítő jel nélkül a név bármely része illeszkedhet."""
    parts = [p.strip().casefold() for p in pattern.split(";") if p.strip()]
    parts = [p if any(c in p for c in "*?[") else f"*{p}*" for p in parts]
    return lambda name: not parts or any(fnmatch.fnmatchcase(name.casefold(), p) for p in parts)


class SearchJob(QThread):
    found = pyqtSignal(int, "QVariantList")   # (keresés sorszáma, találatok)
    done = pyqtSignal(int, str)

    def __init__(self, number, root, pattern, text, hidden, parent=None):
        super().__init__(parent)
        self.number, self.root, self.hidden = number, root, hidden
        self.match = name_matcher(pattern)
        self.text = text.casefold()
        self.stop = False

    def _contains(self, path):
        try:
            if not stat.S_ISREG(os.stat(path).st_mode):
                return False
            tail = ""
            with open(path, "rb") as f:
                first = True
                while block := f.read(CHUNK):
                    if self.stop or first and b"\0" in block[:4096]:   # bináris
                        return False
                    first = False
                    data = tail + block.decode("utf-8", "replace").casefold()
                    if self.text in data:
                        return True
                    tail = data[-len(self.text):]
        except OSError:
            pass
        return False

    def run(self):
        batch, count, stack = [], 0, [self.root]
        while stack and not self.stop and count < LIMIT:
            folder = stack.pop()
            try:
                with os.scandir(folder) as it:
                    entries = sorted(it, key=lambda e: e.name.casefold())
            except OSError:
                continue
            for e in entries:
                if self.stop or count >= LIMIT:
                    break
                if not self.hidden and e.name.startswith("."):
                    continue
                is_dir = e.is_dir(follow_symlinks=False)
                if is_dir:
                    stack.append(e.path)
                if self.match(e.name) and (not self.text or not is_dir and self._contains(e.path)):
                    batch.append({"name": e.name, "path": e.path, "folder": folder, "isDir": is_dir})
                    count += 1
            if len(batch) >= 50 or batch and not count % 7:
                self.found.emit(self.number, batch)
                batch = []
        if batch:
            self.found.emit(self.number, batch)
        note = f"{count} találat"
        if count >= LIMIT:
            note += " (több nem fér ki, szűkítsd a keresést)"
        elif self.stop:
            note += " (leállítva)"
        self.done.emit(self.number, note)
