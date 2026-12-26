"""Mappák és fájlok összehasonlítása."""
import difflib
import os
import stat
import time

from PyQt6.QtCore import QThread, pyqtSignal

from fsmodel import human

CHUNK = 1024 * 1024
LIMIT = 5000
MAX_DIFF = 2 * 1024 * 1024


def same_content(a, b, stop=lambda: False):
    """None, ha egyezik; különben az első eltérő bájt helye."""
    offset = 0
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while not stop():
            x, y = fa.read(CHUNK), fb.read(CHUNK)
            if x != y:
                for i, (p, q) in enumerate(zip(x, y)):
                    if p != q:
                        return offset + i
                return offset + min(len(x), len(y))
            if not x:
                return None
            offset += len(x)
    return None


def _describe(st):
    if st is None:
        return ""
    size = "mappa" if stat.S_ISDIR(st.st_mode) else human(st.st_size)
    return size + " · " + time.strftime("%Y.%m.%d %H:%M", time.localtime(st.st_mtime))


def _listing(folder, hidden):
    with os.scandir(folder) as it:
        return {e.name: e.stat(follow_symlinks=False) for e in it if hidden or not e.name.startswith(".")}


class CompareJob(QThread):
    done = pyqtSignal(int, "QVariantList", str)

    def __init__(self, number, left, right, content, hidden, parent=None):
        super().__init__(parent)
        self.number, self.left, self.right = number, left, right
        self.content, self.hidden = content, hidden
        self.stop = False

    def run(self):
        rows, same, errors, stack = [], 0, 0, [""]
        while stack and not self.stop and len(rows) < LIMIT:
            rel = stack.pop()
            try:
                a = _listing(os.path.join(self.left, rel), self.hidden)
                b = _listing(os.path.join(self.right, rel), self.hidden)
            except OSError:
                errors += 1
                continue
            for name in sorted(set(a) | set(b), key=str.casefold):
                if self.stop or len(rows) >= LIMIT:
                    break
                path = os.path.join(rel, name)
                x, y = a.get(name), b.get(name)
                left, right = os.path.join(self.left, path), os.path.join(self.right, path)
                action = 0            # 1: balról jobbra, -1: jobbról balra, 0: marad
                if y is None:
                    state, action = "csak balra", 1
                elif x is None:
                    state, action = "csak jobbra", -1
                elif stat.S_ISDIR(x.st_mode) and stat.S_ISDIR(y.st_mode):
                    stack.append(path)
                    continue
                elif stat.S_IFMT(x.st_mode) != stat.S_IFMT(y.st_mode):
                    state = "eltérő típus"
                else:
                    try:
                        if stat.S_ISLNK(x.st_mode):
                            equal = os.readlink(left) == os.readlink(right)
                        elif x.st_size != y.st_size:
                            equal = False
                        elif self.content:
                            equal = same_content(left, right, lambda: self.stop) is None
                        else:
                            equal = abs(x.st_mtime - y.st_mtime) <= 2     # FAT: 2 mp pontos
                    except OSError:
                        errors += 1
                        continue
                    if equal:
                        same += 1
                        continue
                    if x.st_mtime > y.st_mtime + 2:
                        state, action = "bal az újabb", 1
                    elif y.st_mtime > x.st_mtime + 2:
                        state, action = "jobb az újabb", -1
                    else:
                        state = "eltér"
                rows.append({"rel": path, "state": state, "action": action,
                             "left": _describe(x), "right": _describe(y),
                             "fixed": state == "eltérő típus"})
        rows.sort(key=lambda r: r["rel"].casefold())
        note = f"{len(rows)} eltérés · {same} egyforma"
        if errors:
            note += f" · {errors} nem olvasható"
        if len(rows) >= LIMIT:
            note += " · a lista nem teljes"
        if self.stop:
            note += " · leállítva"
        self.done.emit(self.number, rows, note)


def diff_files(a, b):
    """{"note", "lines": [{"text", "kind"}]} két fájlról."""
    try:
        for p in (a, b):
            if not stat.S_ISREG(os.stat(p).st_mode):
                return {"note": "Csak rendes fájlokat tudok összehasonlítani.", "lines": []}
        offset = same_content(a, b)
        if offset is None:
            return {"note": "A két fájl tartalma megegyezik.", "lines": []}
        differs = f"A két fájl eltér (az első különbség a(z) {offset}. bájtnál)."
        if max(os.path.getsize(a), os.path.getsize(b)) > MAX_DIFF:
            return {"note": differs + " Soronkénti nézethez túl nagy.", "lines": []}
        texts = []
        for p in (a, b):
            with open(p, "rb") as f:
                raw = f.read()
            if b"\0" in raw:
                return {"note": differs + " Bináris fájl.", "lines": []}
            texts.append(raw.decode("utf-8", "replace").splitlines())
    except OSError as e:
        return {"note": e.strerror or str(e), "lines": []}
    lines = []
    for n, line in enumerate(difflib.unified_diff(*texts, lineterm="", n=3)):
        if n < 2:
            continue
        kind = {"@": "head", "+": "add", "-": "del"}.get(line[:1], "")
        lines.append({"text": line, "kind": kind})
        if len(lines) >= LIMIT:
            break
    return {"note": differs + ("" if lines else " Csak a sorvégekben."), "lines": lines}
