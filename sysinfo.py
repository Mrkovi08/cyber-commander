"""Rendszerinfó a fejlécnek, /proc és /sys alapján."""
import glob
import os
import platform
import re

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal


def read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def cpu_name():
    m = re.search(r"model name\s*:\s*(.+)", read("/proc/cpuinfo"))
    if not m:
        return ""
    name = re.sub(r"\(R\)|\(TM\)|CPU|\d+th Gen|Intel Core|with .*|@.*", "", m.group(1))
    return " ".join(name.split())


def temp_file():
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        if read(hw + "/name") in ("coretemp", "k10temp", "zenpower"):
            return hw + "/temp1_input"
    return ""


class SysInfo(QObject):
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        os_name = re.search(r'^PRETTY_NAME="?([^"\n]+)', read("/etc/os-release"), re.M)
        self._system = (f"{platform.node()} · {os_name.group(1) if os_name else 'Linux'}\n"
                        + " · ".join(filter(None, ["kernel " + platform.release(), cpu_name()])))
        self._temp_file = temp_file()
        self._last = (0, 0)
        self._stats = {}
        self._timer = QTimer(self, interval=2000)
        self._timer.timeout.connect(self.update)
        self._timer.start()
        self.update()

    def update(self):
        stats = {}
        ticks = [int(x) for x in read("/proc/stat").split("\n")[0].split()[1:9]]
        if ticks:
            total, idle = sum(ticks), ticks[3] + ticks[4]
            dt, di = total - self._last[0], idle - self._last[1]
            self._last = (total, idle)
            stats["cpu"] = max(0.0, min(1.0, 1 - di / dt)) if dt > 0 else 0.0
        mem = {k: int(v) for k, v in re.findall(r"(\w+):\s+(\d+)", read("/proc/meminfo"))}
        if "MemAvailable" in mem:
            used = mem["MemTotal"] - mem["MemAvailable"]
            stats["ram"] = used / mem["MemTotal"]
            stats["ramText"] = f"{used / 1048576:.1f} / {mem['MemTotal'] / 1048576:.1f} GB"
        temp = read(self._temp_file) if self._temp_file else ""
        if temp:
            stats["temp"] = int(temp) // 1000
        try:
            v = os.statvfs("/")
            stats["disk"] = 1 - v.f_bavail / v.f_blocks
            stats["diskText"] = f"{v.f_bavail * v.f_frsize / 1024 ** 3:.0f} GB szabad"
        except (OSError, ZeroDivisionError):
            pass
        for bat in glob.glob("/sys/class/power_supply/BAT*"):
            level = read(bat + "/capacity")
            if level:
                stats["battery"] = int(level)
                stats["charging"] = read(bat + "/status") == "Charging"
                break
        up = int(float(read("/proc/uptime", "0").split()[0]))
        d, h, m = up // 86400, up // 3600 % 24, up // 60 % 60
        stats["uptime"] = (f"{d} nap " if d else "") + f"{h} ó {m} p"
        self._stats = stats
        self.changed.emit()

    @pyqtProperty(str, constant=True)
    def system(self):
        return self._system

    @pyqtProperty("QVariantMap", notify=changed)
    def stats(self):
        return self._stats
