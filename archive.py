"""Archívumok mappaként: listázás, kicsomagolás, ZIP szerkesztése, becsomagolás.

Az archívumon belüli elemek útvonala egyszerűen „/mappa/fajl.zip/belso/elem”.
Szerkeszteni csak a ZIP-alapúakat lehet; a tar, 7z és rar csak olvasható.
Minden módosítás új fájlba készül, és csak siker esetén váltja le az eredetit.
"""
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import zipfile
from typing import NamedTuple

from fileops import CHUNK, Cancelled, Job

ZIP_EXT = (".zip", ".jar", ".cbz", ".mcpack", ".mcaddon", ".mrpack")
TAR_EXT = (".tar", ".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz2", ".tar.zst")
SEVEN_EXT = (".7z", ".rar")
PACK_EXT = (".zip", ".7z", ".tar.gz")


class Entry(NamedTuple):
    is_dir: bool
    size: int
    mtime: float
    raw: str          # az archívumban tárolt eredeti név


def format_of(path):
    name = path.lower()
    for fmt, extensions in (("zip", ZIP_EXT), ("tar", TAR_EXT), ("7z", SEVEN_EXT)):
        if name.endswith(extensions):
            return fmt
    return None


def split(path):
    """(archívum, belső útvonal), ha az útvonal archívumot vagy abban lévő elemet jelöl."""
    if not path.startswith("/") or os.path.isdir(path):
        return None
    current, parts = path, []
    while True:
        if os.path.isfile(current):
            return (current, "/".join(reversed(parts))) if format_of(current) else None
        parent = os.path.dirname(current)
        if parent == current or os.path.isdir(current):
            return None
        parts.append(os.path.basename(current))
        current = parent


def inside(path):
    """Mint a split, de magát az archívumfájlt rendes fájlnak tekinti."""
    found = split(path)
    return found if found and found[1] else None


def editable(archive):
    return format_of(archive) == "zip" and os.access(archive, os.W_OK)


def clean_name(name):
    """Biztonságos belső név; None, ha kifelé mutatna."""
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or ".." in parts or "\0" in name:
        return None
    return "/".join(parts)


def zip_name(info):
    # UTF-8 jelző nélkül a zipfile cp437-nek veszi, pedig sokszor UTF-8
    if not info.flag_bits & 0x800:
        try:
            return info.filename.encode("cp437").decode("utf-8")
        except UnicodeError:
            pass
    return info.filename


def _stamp(date_time):
    try:
        return time.mktime((*date_time, 0, 0, -1))
    except (ValueError, OverflowError):
        return 0


_cache = {}


def index(archive):
    """{belső útvonal: Entry}; a hiányzó szülőmappákat is pótolja."""
    st = os.stat(archive)
    key = (st.st_mtime_ns, st.st_size, st.st_ino)
    if archive in _cache and _cache[archive][0] == key:
        return _cache[archive][1]
    entries = {}

    def add(raw, is_dir, size, mtime):
        name = clean_name(raw)
        if name:
            entries[name] = Entry(is_dir, 0 if is_dir else size, mtime, raw)

    fmt = format_of(archive)
    try:
        if fmt == "zip":
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    add(zip_name(info), info.is_dir(), info.file_size, _stamp(info.date_time))
        elif fmt == "tar":
            with tarfile.open(archive) as t:
                for m in t:
                    if m.isdir() or m.isreg():
                        add(m.name, m.isdir(), m.size, m.mtime)
        else:
            _list_7z(archive, add)
    except OSError:
        raise
    except Exception as e:
        raise OSError(0, f"Sérült vagy nem támogatott archívum ({e})") from e
    for name in list(entries):
        parent = name.rpartition("/")[0]
        while parent and parent not in entries:
            entries[parent] = Entry(True, 0, entries[name].mtime, parent)
            parent = parent.rpartition("/")[0]
    _cache[archive] = (key, entries)
    return entries


def _run_7z(*args, cwd=None, check_cancel=None):
    if not shutil.which("7z"):
        raise OSError(0, "Ehhez a 7z program kell (7zip csomag).")
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(["7z", *args], cwd=cwd, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                if check_cancel:
                    check_cancel()
                time.sleep(0.05)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        out.seek(0)
        text = out.read().decode("utf-8", "surrogateescape")
    if proc.returncode:
        raise OSError(0, "A 7z hibát jelzett (sérült vagy jelszavas archívum?).")
    return text


def _list_7z(archive, add):
    text = _run_7z("l", "-slt", "-sccUTF-8", "-p-", "--", archive)
    for block in text.partition("\n----------\n")[2].split("\n\n"):
        data = dict(line.partition(" = ")[::2] for line in block.splitlines() if " = " in line)
        if "Path" not in data:
            continue
        is_dir = data.get("Folder") == "+" or data.get("Attributes", "").startswith("D")
        try:
            mtime = time.mktime(time.strptime(data.get("Modified", "")[:19], "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            mtime = 0
        add(data["Path"], is_dir, int(data.get("Size") or 0), mtime)


def children(archive, folder):
    """[(név, Entry)] egy belső mappában."""
    entries = index(archive)
    if folder and not (folder in entries and entries[folder].is_dir):
        raise OSError(0, "Nincs ilyen mappa az archívumban.")
    prefix = folder + "/" if folder else ""
    return [(n[len(prefix):], e) for n, e in entries.items()
            if n.startswith(prefix) and "/" not in n[len(prefix):]]


def entry(path):
    found = inside(path)
    if not found:
        return None
    try:
        return index(found[0]).get(found[1])
    except OSError:
        return None


# ------------------------------------------------------------------ kicsomagolás

def extract(archive, names, outdir, check=lambda: None, advance=lambda n, name: None):
    """A megadott elemeket (mappát tartalmastul) az outdir alá teszi; a kész útvonalakat adja."""
    entries = index(archive)
    wanted, roots = {}, []           # belső név -> cél
    for name in names:
        if name not in entries:
            raise OSError(0, f"Nincs ilyen elem az archívumban: {name}")
        target = os.path.join(outdir, name.rpartition("/")[2])
        roots.append(target)
        wanted[name] = target
        if entries[name].is_dir:
            for other in entries:
                if other.startswith(name + "/"):
                    wanted[other] = os.path.join(target, other[len(name) + 1:])
    for name, target in wanted.items():
        os.makedirs(target if entries[name].is_dir else os.path.dirname(target), exist_ok=True)
    files = {entries[n].raw: t for n, t in wanted.items() if not entries[n].is_dir}

    def write(source, target, mtime):
        with open(target, "wb") as out:
            while block := source.read(CHUNK):
                check()
                out.write(block)
                advance(len(block), os.path.basename(target))
        if mtime:
            os.utime(target, (mtime, mtime))

    fmt = format_of(archive)
    try:
        if fmt == "zip":
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    raw = zip_name(info)
                    if raw in files:
                        check()
                        with z.open(info) as source:
                            write(source, files[raw], _stamp(info.date_time))
        elif fmt == "tar":
            with tarfile.open(archive) as t:
                for m in t:
                    if m.isreg() and m.name in files:
                        check()
                        with t.extractfile(m) as source:
                            write(source, files[m.name], m.mtime)
        elif files:
            with tempfile.TemporaryDirectory(prefix=".cyber-7z-", dir=outdir) as tmp:
                raws = list(files)
                for i in range(0, len(raws), 400):
                    _run_7z("x", "-y", "-p-", "-spd", f"-o{tmp}", "--", archive, *raws[i:i + 400],
                            check_cancel=check)
                for raw, target in files.items():
                    source = os.path.join(tmp, raw)
                    # szimbolikus linket nem veszünk át: kifelé mutathat
                    if (not os.path.isfile(source) or os.path.islink(source)
                            or os.path.realpath(source) != os.path.join(os.path.realpath(tmp), raw)):
                        raise OSError(0, f"Nem csomagolható ki: {raw}")
                    os.replace(source, target)
    except (OSError, Cancelled):
        raise
    except RuntimeError as e:
        raise OSError(0, "Jelszavas archívum, ezt nem tudom kicsomagolni.") from e
    except Exception as e:
        raise OSError(0, f"Sérült vagy nem támogatott archívum ({e})") from e
    return roots


# ------------------------------------------------------------------ ZIP módosítása

def rewrite(archive, transform=lambda name: name, add=(), check=lambda: None,
            advance=lambda n, name: None):
    """Új ZIP-et ír: transform(név) -> új név vagy None (törlés); add: [(név, forrás|None)]."""
    if not editable(archive):
        raise OSError(0, "Ez az archívum csak olvasható (szerkeszteni csak ZIP-et tudok).")
    real = os.path.realpath(archive)
    fd, tmp = tempfile.mkstemp(prefix=".cyber-", suffix=".zip", dir=os.path.dirname(real))
    os.close(fd)
    try:
        with zipfile.ZipFile(real) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
            if any(i.flag_bits & 1 for i in src.infolist()):
                raise OSError(0, "Jelszavas ZIP-et nem módosítok, mert elveszne a jelszó.")
            dst.comment = src.comment
            added = {name for name, _ in add}
            for info in src.infolist():
                check()
                raw = zip_name(info)
                name = clean_name(raw)
                new = transform(name) if name else raw
                if new is None or name in added:
                    continue
                out = zipfile.ZipInfo(new + "/" if info.is_dir() and name else new,
                                      info.date_time)
                out.compress_type = info.compress_type
                out.external_attr = info.external_attr
                out.comment = info.comment
                if info.is_dir():
                    dst.writestr(out, b"")
                    continue
                with src.open(info) as r, dst.open(out, "w", force_zip64=True) as w:
                    while block := r.read(CHUNK):
                        check()
                        w.write(block)
            for name, source in add:
                check()
                if source is None:
                    dst.writestr(zipfile.ZipInfo(name + "/", time.localtime()[:6]), b"")
                else:
                    _zip_file(dst, source, name, check, advance)
        os.chmod(tmp, stat.S_IMODE(os.stat(real).st_mode))
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _zip_file(z, source, name, check, advance):
    info = zipfile.ZipInfo.from_file(source, name, strict_timestamps=False)
    info.compress_type = zipfile.ZIP_DEFLATED
    with open(source, "rb") as r, z.open(info, "w", force_zip64=True) as w:
        while block := r.read(CHUNK):
            check()
            w.write(block)
            advance(len(block), os.path.basename(source))


def remove(archive, names, check=lambda: None):
    gone = set(names)
    prefixes = tuple(n + "/" for n in gone)
    # a kiürült szülőmappák maradjanak meg
    entries = index(archive)
    left = {n for n in entries if n not in gone and not n.startswith(prefixes)}
    keep = []
    for n in gone:
        parent = n.rpartition("/")[0]
        if parent in left and not any(o.startswith(parent + "/") for o in left):
            keep.append((parent, None))
    rewrite(archive, lambda n: None if n in gone or n.startswith(prefixes) else n,
            sorted(set(keep)), check)


def rename(path, new_name):
    archive, name = inside(path)
    entries = index(archive)
    parent = name.rpartition("/")[0]
    target = f"{parent}/{new_name}" if parent else new_name
    if target == name:
        return
    if target in entries:
        raise OSError(0, "Már van ilyen nevű elem.")

    def transform(n):
        if n == name:
            return target
        return target + n[len(name):] if n.startswith(name + "/") else n

    rewrite(archive, transform)


def create(folder, name, is_dir):
    archive, inner = split(folder)
    target = f"{inner}/{name}" if inner else name
    if target in index(archive):
        raise OSError(0, "Már van ilyen nevű elem.")
    if is_dir:
        rewrite(archive, add=[(target, None)])
    else:
        with tempfile.NamedTemporaryFile() as empty:
            rewrite(archive, add=[(target, empty.name)])


# ------------------------------------------------------------------ háttérfeladatok

class ArchiveJob(Job):
    """Másolás, mozgatás, törlés archívumból és archívumba, be- és kicsomagolás."""

    def run(self):
        try:
            if self.op in ("trash", "delete"):
                self._remove()
            elif self.op == "pack":
                self._pack()
            elif self.op == "unpack":
                self._unpack()
            elif split(self.dest):
                self._into()
            else:
                self._out()
        except Cancelled:
            self._errors.append("Megszakítva.")
        except OSError as e:
            self._errors.append(e.strerror or str(e))
        except Exception as e:      # a felületnek mindig szólni kell
            self._errors.append(str(e))
        self.done.emit("\n".join(self._errors[:8]))

    def _by_archive(self, paths):
        groups = {}
        for p in paths:
            archive, name = inside(p)
            groups.setdefault(archive, []).append(name)
        return groups

    def _count(self, groups):
        self._done, total = 0, 0
        for archive, names in groups.items():
            prefixes = tuple(n + "/" for n in names)
            total += sum(e.size for n, e in index(archive).items()
                         if n in names or n.startswith(prefixes))
        self._total = max(1, total)

    def _remove(self):
        for archive, names in self._by_archive(self.sources).items():
            self.progress.emit(0, os.path.basename(archive))
            remove(archive, names, self._check)

    def _out(self):
        """Archívumból mappába: előbb ideiglenes helyre, onnan a szokásos ütközéskezeléssel."""
        os.makedirs(self.dest, exist_ok=True)
        groups = self._by_archive(self.sources)
        move = self.op == "move"
        if move and not all(editable(a) for a in groups):
            raise OSError(0, "Csak olvasható archívumból nem lehet mozgatni, csak másolni.")
        self._count(groups)
        with tempfile.TemporaryDirectory(prefix=".cyber-ki-", dir=self.dest) as tmp:
            staged = []
            for n, (archive, names) in enumerate(groups.items()):
                part = os.path.join(tmp, str(n))
                os.mkdir(part)
                staged += [(archive, name, path) for name, path in
                           zip(names, extract(archive, names, part, self._check, self._advance))]
            self.op, self.sources = "move", [path for _, _, path in staged]
            self._done = 0
            self._transfer()
            if move:
                # csak azt töröljük az archívumból, ami hiánytalanul megérkezett
                for archive in groups:
                    arrived = [name for a, name, path in staged
                               if a == archive and not os.path.lexists(path)]
                    if arrived:
                        remove(archive, arrived, self._check)

    def _into(self):
        """Mappából vagy másik archívumból ZIP-be."""
        archive, folder = split(self.dest)
        if not editable(archive):
            raise OSError(0, "Ebbe az archívumba nem tudok írni (csak ZIP szerkeszthető).")
        if folder:
            found = index(archive).get(folder)
            if not found or not found.is_dir:
                raise OSError(0, "Nincs ilyen mappa az archívumban.")
        virtual = [p for p in self.sources if inside(p)]
        for p in virtual:
            a, name = inside(p)
            if a == archive and (folder == name or folder.startswith(name + "/")
                                 or name.rpartition("/")[0] == folder):
                raise OSError(0, "A forrás és a cél ugyanaz, vagy mappát tennél önmagába.")
        move = self.op == "move"
        groups = self._by_archive(virtual)
        if move and not all(editable(a) for a in groups):
            raise OSError(0, "Csak olvasható archívumból nem lehet mozgatni, csak másolni.")
        with tempfile.TemporaryDirectory(prefix="cyber-be-") as tmp:
            sources = [(p, p) for p in self.sources if not inside(p)]   # (eredeti, fájl)
            for n, (a, names) in enumerate(groups.items()):
                part = os.path.join(tmp, str(n))
                os.mkdir(part)
                paths = extract(a, names, part, self._check)
                sources += [(f"{a}/{name}", path) for name, path in zip(names, paths)]
            complete = self._add(archive, folder, sources)
            if move:
                for a in groups:
                    names = [inside(o)[1] for o in complete if inside(o) and inside(o)[0] == a]
                    if names:
                        remove(a, names, self._check)
                for original in complete:
                    if inside(original) or not os.path.lexists(original):
                        continue
                    if os.path.isdir(original) and not os.path.islink(original):
                        shutil.rmtree(original)
                    else:
                        os.remove(original)

    def _add(self, archive, folder, sources):
        """A hiánytalanul bekerült eredeti útvonalakat adja vissza."""
        entries = index(archive)
        real_archive = os.path.realpath(archive)
        add, complete, size = [], [], 0
        for original, path in sources:
            top = os.path.basename(original.rstrip("/"))
            top = f"{folder}/{top}" if folder else top
            whole = True
            pending = [(path, top)]
            while pending:
                self._check()
                current, name = pending.pop()
                existing = entries.get(name)
                mode = os.stat(current, follow_symlinks=False).st_mode
                if stat.S_ISDIR(mode):
                    if existing and not existing.is_dir:
                        self._errors.append(f"Mappa és fájl ütközik, kihagyva: {name}")
                        whole = False
                        continue
                    with os.scandir(current) as it:
                        inner = [(e.path, f"{name}/{e.name}") for e in it]
                    if not inner and not existing:
                        add.append((name, None))
                    pending += inner
                elif os.path.isfile(current) and os.path.realpath(current) != real_archive:
                    if existing and (existing.is_dir
                                     or self._ask(f"{archive}/{name}") != "overwrite"):
                        whole = False
                        continue
                    add.append((name, current))
                    size += os.path.getsize(current)
                else:
                    self._errors.append(f"Kihagyva (különleges fájl vagy link): {current}")
                    whole = False
            if whole:
                complete.append(original)
        if add:
            self._done, self._total = 0, max(1, size)
            rewrite(archive, add=add, check=self._check, advance=self._advance)
        return complete

    def _pack(self):
        target = self.dest
        if os.path.lexists(target):
            raise OSError(0, "Már van ilyen nevű fájl.")
        if not target.lower().endswith(PACK_EXT):
            raise OSError(0, "A név vége .zip, .7z vagy .tar.gz legyen.")
        if any(inside(p) for p in self.sources):
            raise OSError(0, "Archívumon belüli elemet előbb másolj ki.")
        folder = os.path.dirname(target)
        os.makedirs(folder, exist_ok=True)
        self._total = max(1, sum(self._size(p) for p in self.sources))
        with tempfile.TemporaryDirectory(prefix=".cyber-csomag-", dir=folder) as tmp:
            temporary = os.path.join(tmp, os.path.basename(target))
            skip = os.path.realpath(tmp)

            def walk():
                for source in self.sources:
                    pending = [(source, os.path.basename(source))]
                    while pending:
                        self._check()
                        path, name = pending.pop()
                        if os.path.realpath(path) == skip:
                            continue
                        if os.path.isdir(path) and not os.path.islink(path):
                            yield path, name, True
                            with os.scandir(path) as it:
                                pending += [(e.path, f"{name}/{e.name}") for e in it]
                        elif os.path.isfile(path):
                            yield path, name, False
                        else:
                            self._errors.append(f"Kihagyva (különleges fájl vagy link): {path}")

            if target.lower().endswith(".zip"):
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as z:
                    for path, name, is_dir in walk():
                        if is_dir:
                            z.writestr(zipfile.ZipInfo(name + "/", time.localtime()[:6]), b"")
                        else:
                            _zip_file(z, path, name, self._check, self._advance)
            elif target.lower().endswith(".tar.gz"):
                with tarfile.open(temporary, "w:gz") as t:
                    for path, name, is_dir in walk():
                        t.add(path, name, recursive=False)
                        if not is_dir:
                            self._advance(os.path.getsize(path), os.path.basename(path))
            else:
                parents = {os.path.dirname(p) for p in self.sources}
                if len(parents) != 1:
                    raise OSError(0, "7z-be csak egy mappából tudok csomagolni.")
                self.progress.emit(0, os.path.basename(target))
                _run_7z("a", "-spd", "--", temporary,
                        *[os.path.basename(p) for p in self.sources],
                        cwd=parents.pop(), check_cancel=self._check)
            os.rename(temporary, target)

    def _unpack(self):
        """Teljes archívum egy új, az archívumról elnevezett mappába."""
        for archive in self.sources:
            stem = os.path.basename(archive)
            for ext in sorted(ZIP_EXT + TAR_EXT + SEVEN_EXT, key=len, reverse=True):
                if stem.lower().endswith(ext):
                    stem = stem[:-len(ext)] or "kicsomagolt"
                    break
            entries = index(archive)
            top = [n for n in entries if "/" not in n]
            os.makedirs(self.dest, exist_ok=True)
            self._count({archive: top})
            target, n = os.path.join(self.dest, stem), 1
            while os.path.lexists(target):
                target, n = os.path.join(self.dest, f"{stem}-{n}"), n + 1
            with tempfile.TemporaryDirectory(prefix=".cyber-ki-", dir=self.dest) as tmp:
                part = os.path.join(tmp, "x")
                os.mkdir(part)
                extract(archive, top, part, self._check, self._advance)
                os.rename(part, target)
