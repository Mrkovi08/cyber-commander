"""Másolás / mozgatás / törlés háttérszálon. Meglévő fájlt csak kérdés után ír felül."""
import errno
import os
import shutil
import stat
import threading
import uuid

from PyQt6.QtCore import QFile, QThread, pyqtSignal

CHUNK = 4 * 1024 * 1024


class Cancelled(Exception):
    pass


class Job(QThread):
    progress = pyqtSignal(float, str)
    conflict = pyqtSignal(str)
    done = pyqtSignal(str)  # hibaüzenet, üres ha minden rendben

    def __init__(self, op, sources, dest="", new_name="", parent=None):
        super().__init__(parent)
        self.op, self.sources, self.dest, self.new_name = op, sources, dest, new_name
        self._cancel = False
        self._answer = threading.Event()
        self._choice = ""
        self._all = ""
        self._errors = []
        self._total = 1
        self._done = 0

    def cancel(self):
        self._cancel = True
        self._answer.set()

    def resolve(self, choice, for_all):
        self._choice = choice
        if for_all:
            self._all = choice
        self._answer.set()

    def run(self):
        try:
            if self.op in ("copy", "move"):
                self._transfer()
            elif self.op == "trash":
                self._trash()
            else:
                self._delete()
        except Cancelled:
            self._errors.append("Megszakítva.")
        except Exception as e:  # a felületnek mindig szólni kell
            self._errors.append(str(e))
        text = "\n".join(self._errors[:8])
        if len(self._errors) > 8:
            text += f"\n… és még {len(self._errors) - 8} hiba"
        self.done.emit(text)

    def _check(self):
        if self._cancel:
            raise Cancelled

    def _trash(self):
        for n, p in enumerate(self.sources):
            self._check()
            self.progress.emit(n / len(self.sources), os.path.basename(p))
            ok, _ = QFile.moveToTrash(p)
            if not ok:
                self._errors.append(f"Nem tehető a Kukába: {p}")

    def _delete(self):
        for n, p in enumerate(self.sources):
            self._check()
            self.progress.emit(n / len(self.sources), os.path.basename(p))
            try:
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
            except OSError as e:
                self._errors.append(f"{p}: {e.strerror}")

    def _size(self, path):
        self._check()
        try:
            st = os.lstat(path)
            if stat.S_ISDIR(st.st_mode):
                return sum(self._size(e.path) for e in os.scandir(path))
            return st.st_size
        except OSError:
            return 0

    def _transfer(self):
        if not os.path.isdir(self.dest):
            os.makedirs(self.dest)
        self._total = max(1, sum(self._size(p) for p in self.sources))
        dest_real = os.path.realpath(self.dest)
        for src in self.sources:
            name = self.new_name if self.new_name and len(self.sources) == 1 else os.path.basename(src)
            target = os.path.join(self.dest, name)
            if os.path.isdir(src) and not os.path.islink(src):
                real = os.path.realpath(src)
                if dest_real == real or dest_real.startswith(real + os.sep):
                    self._errors.append(f"Mappa nem rakható önmagába: {src}")
                    continue
            self._one(src, target)

    def _ask(self, target):
        if self._all:
            return self._all
        self._answer.clear()
        self._choice = "skip"
        self.conflict.emit(target)
        self._answer.wait()
        self._check()
        return self._choice

    def _advance(self, n, name):
        self._done += n
        self.progress.emit(min(1.0, self._done / self._total), name)

    def _one(self, src, target):
        """True, ha az elem hiánytalanul átkerült."""
        self._check()
        name = os.path.basename(src)
        try:
            st = os.lstat(src)
            is_dir = stat.S_ISDIR(st.st_mode)
            if os.path.lexists(target):
                if os.path.samestat(st, os.lstat(target)):
                    self._errors.append(f"A forrás és a cél ugyanaz: {src}")
                    return False
                target_dir = os.path.isdir(target) and not os.path.islink(target)
                if is_dir != target_dir:
                    self._errors.append(f"Mappa és fájl ütközik, kihagyva: {target}")
                    return False
                if not is_dir and self._ask(target) != "overwrite":
                    self._advance(st.st_size, name)
                    return False
            if self.op == "move" and not (is_dir and os.path.isdir(target)):
                size = self._size(src)
                try:
                    os.rename(src, target)
                    self._advance(size, name)
                    return True
                except OSError as e:
                    if e.errno != errno.EXDEV:
                        raise
            if is_dir:
                os.makedirs(target, exist_ok=True)
                complete = True
                with os.scandir(src) as it:
                    children = list(it)
                for child in children:
                    complete &= self._one(child.path, os.path.join(target, child.name))
                shutil.copystat(src, target)
                if self.op == "move" and complete:
                    os.rmdir(src)
                return complete
            self._copy_file(src, target, st)
            if self.op == "move":
                os.remove(src)
            return True
        except OSError as e:
            self._errors.append(f"{src}: {e.strerror or e}")
            return False

    def _copy_file(self, src, target, st):
        # ideiglenes fájlba írunk, így hiba vagy megszakítás esetén a régi cél megmarad
        tmp = os.path.join(os.path.dirname(target), f".cyber-{uuid.uuid4().hex}.part")
        try:
            if stat.S_ISLNK(st.st_mode):
                os.symlink(os.readlink(src), tmp)
            elif stat.S_ISREG(st.st_mode):
                with open(src, "rb") as fi, open(tmp, "xb") as fo:
                    while block := fi.read(CHUNK):
                        self._check()
                        fo.write(block)
                        self._advance(len(block), os.path.basename(src))
                try:
                    shutil.copystat(src, tmp)
                except OSError:
                    pass  # pl. FAT meghajtón nem minden jog menthető
            else:
                raise OSError(errno.EINVAL, "Különleges fájl, nem másolható")
            os.replace(tmp, target)
        finally:
            if os.path.lexists(tmp):
                os.remove(tmp)
