"""Egyszerű kódszínezés a beépített szerkesztőhöz."""
import os
import re

from PyQt6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat

KEYWORDS = ("def class return if elif else for while in not and or is None True False import from as "
            "with try except finally raise yield lambda pass break continue function const let var new "
            "this null true false public private protected static final void int float double boolean "
            "char long switch case default do then fi done esac local end fn mut pub struct enum impl "
            "use package extends implements interface async await property signal").split()
HASH = {"py", "sh", "bash", "zsh", "fish", "conf", "toml", "yaml", "yml", "ini", "cfg", "desktop",
        "service", "properties"}
SLASH = {"js", "mjs", "ts", "tsx", "java", "kt", "c", "h", "cpp", "hpp", "rs", "go", "qml", "glsl",
         "fsh", "vsh", "css", "jsonc", "gradle", "php"}


def fmt(color, italic=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    f.setFontItalic(italic)
    return f


class Highlighter(QSyntaxHighlighter):
    def __init__(self, document, path, light=False):
        super().__init__(document)
        ext = os.path.splitext(path)[1][1:].lower()
        comment = "#" if ext in HASH else "//" if ext in SLASH else "--" if ext in ("lua", "sql") else None
        self.rules = []
        if ext in ("md", "markdown"):
            self.rules = [(r"^#{1,6} .*", fmt("#38e1ff")), (r"`[^`]*`", fmt("#9dffb0")),
                          (r"\*\*[^*]+\*\*", fmt("#ff7ad9"))]
        elif ext in ("xml", "html", "htm", "svg"):
            self.rules = [(r"</?[\w:-]+|/?>", fmt("#38e1ff")), (r'"[^"]*"', fmt("#9dffb0"))]
        elif comment or ext == "json":
            parts = [r'(?P<str>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')']
            if comment:
                parts.append(f"(?P<com>{re.escape(comment)}.*)")
            parts.append(r"(?P<kw>\b(?:" + "|".join(KEYWORDS) + r")\b)")
            parts.append(r"(?P<num>\b\d+(?:\.\d+)?\b)")
            self.combined = re.compile("|".join(parts))
        self.formats = {"str": fmt("#9dffb0"), "com": fmt("#6b7694", True),
                        "kw": fmt("#ff7ad9"), "num": fmt("#ffcf6b")}
        self.combined = getattr(self, "combined", None)
        if light:  # világos háttéren sötétebb színek
            for f in [*self.formats.values(), *(f for _, f in self.rules)]:
                f.setForeground(f.foreground().color().darker(230))

    def highlightBlock(self, text):
        if len(text) > 4000:
            return
        # a Qt UTF-16 egységekben számol, a Python kódpontokban
        def pos(i):
            return len(text[:i].encode("utf-16-le")) // 2
        if self.combined:
            for m in self.combined.finditer(text):
                self.setFormat(pos(m.start()), pos(m.end()) - pos(m.start()), self.formats[m.lastgroup])
        for pattern, f in self.rules:
            for m in re.finditer(pattern, text):
                self.setFormat(pos(m.start()), pos(m.end()) - pos(m.start()), f)
