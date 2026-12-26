"""Csoportos átnevezés: előnézet és biztonságos végrehajtás (felülírás soha)."""
import os
import re
import time
import uuid


def _case(text, mode):
    return {1: text.lower(), 2: text.upper(), 3: text.title()}.get(mode, text)


def plan(paths, o):
    """[{path, old, new, error}] a beállítások alapján.

    Maszkok: [N] név, [E] kiterjesztés, [C] számláló, [D] módosítás dátuma.
    """
    start, digits = int(o.get("start") or 0), max(1, min(9, int(o.get("digits") or 1)))
    out = []
    for n, path in enumerate(paths):
        old = os.path.basename(path)
        if os.path.isdir(path):
            stem, ext = old, ""
        else:
            stem, ext = os.path.splitext(old)
            ext = ext[1:]
        try:
            date = time.strftime("%Y-%m-%d", time.localtime(os.lstat(path).st_mtime))
        except OSError:
            date = ""
        values = {"N": stem, "E": ext, "C": str(start + n).zfill(digits), "D": date}

        def fill(mask):
            return re.sub(r"\[([NECD])\]", lambda m: values[m[1]], mask)

        new_ext = fill(o.get("ext", "[E]"))
        new = fill(o.get("name", "[N]")) + ("." + new_ext if new_ext else "")
        if o.get("search"):
            new = new.replace(o["search"], o.get("replace", ""))
        new = _case(new, int(o.get("case") or 0))
        out.append({"path": path, "old": old, "new": new, "error": ""})

    moving = {e["path"] for e in out if e["new"] != e["old"]}
    targets = {}
    for e in out:
        target = os.path.join(os.path.dirname(e["path"]), e["new"])
        targets[target] = targets.get(target, 0) + 1
    for e in out:
        target = os.path.join(os.path.dirname(e["path"]), e["new"])
        if e["new"] in ("", ".", "..") or "/" in e["new"] or "\0" in e["new"]:
            e["error"] = "érvénytelen név"
        elif targets[target] > 1:
            e["error"] = "két elem kapná ugyanezt a nevet"
        elif e["path"] in moving and target not in moving and os.path.lexists(target) \
                and not os.path.samefile(os.path.dirname(e["path"]), target) \
                and not os.path.samestat(os.lstat(e["path"]), os.lstat(target)):
            e["error"] = "már létezik"
    return out


def apply(entries):
    """Hibaüzenet, üres ha sikerült. Hiba esetén mindent visszanevez."""
    if any(e["error"] for e in entries):
        return "Az előnézetben hibás sorok vannak."
    todo = [e for e in entries if e["new"] != e["old"]]
    done = []      # (honnan, hová), a visszagörgetéshez
    try:
        staged = []
        # előbb ideiglenes névre, így a névcsere (a↔b) is működik
        for e in todo:
            folder = os.path.dirname(e["path"])
            tmp = os.path.join(folder, f".cyber-ren-{uuid.uuid4().hex}")
            os.rename(e["path"], tmp)
            done.append((e["path"], tmp))
            staged.append((tmp, os.path.join(folder, e["new"])))
        for tmp, target in staged:
            if os.path.lexists(target):
                raise FileExistsError(17, "Már létezik: " + os.path.basename(target))
            os.rename(tmp, target)
            done.append((tmp, target))
    except OSError as error:
        for source, target in reversed(done):
            try:
                os.rename(target, source)
            except OSError:
                pass
        return error.strerror or str(error)
    return ""
