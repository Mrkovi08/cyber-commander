"""Virtuális gépek (QEMU/KVM): beállítás, indítás, leállítás, közös mappa.

Minden gép egy mappa a ~/VM-ek alatt (vm.json, disk.qcow2). A gép a saját ablakában
fut, és akkor is megy tovább, ha a Cyber Commandert bezárod.
"""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import time

from PyQt6.QtCore import QFile, QObject, pyqtProperty, pyqtSlot

ROOT = os.path.expanduser("~/VM-ek")
QEMU = "qemu-system-x86_64"
VIRTIOFSD = "/usr/lib/virtiofsd"
CODE = "/usr/share/edk2/x64/OVMF_CODE.4m.fd"
VARS = "/usr/share/edk2/x64/OVMF_VARS.4m.fd"
DISPLAY = "gtk"


def _host_memory():
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 1024 ** 2


def _probe(*args):
    try:
        return subprocess.run([QEMU, *args], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _arg(path):
    return path.replace(",", ",,")      # a QEMU a vesszőt elválasztónak veszi


def _runtime(name, suffix):
    folder = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "cyber-vm")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    return os.path.join(folder, name + suffix)


def _pid(name):
    """A futó gép folyamatazonosítója, vagy 0."""
    try:
        with open(_runtime(name, ".pid"), encoding="ascii") as f:
            pid = int(f.read())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            args = f.read().split(b"\0")
    except (OSError, ValueError):
        return 0
    return pid if _runtime(name, ".pid").encode() in args else 0


def _answers(name, process):
    """True, ha a QEMU felállt: a vezérlő csatornán csak akkor köszön."""
    end = time.monotonic() + 15
    while time.monotonic() < end and process.poll() is None:
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(10)
                s.connect(_runtime(name, ".qmp"))
                return b"QMP" in s.recv(200)
        except FileNotFoundError:
            time.sleep(0.05)
        except OSError:
            return False
    return False


def load(name):
    with open(os.path.join(ROOT, name, "vm.json"), encoding="utf-8") as f:
        return json.load(f)


def command(c, devices, audio):
    """A QEMU parancssora egy beállításhoz."""
    name, folder = c["name"], os.path.join(ROOT, c["name"])
    windows = c.get("system") == "windows"
    disk = os.path.join(folder, "disk.qcow2")
    with open(disk, "rb") as f:
        fmt = "qcow2" if f.read(4) == b"QFI\xfb" else "raw"
    args = [QEMU, "-name", name, "-machine", "q35,accel=kvm", "-cpu", "host",
            "-smp", str(c["cpus"]), "-m", f"{c['ram']}M",
            "-object", f"memory-backend-memfd,id=mem,size={c['ram']}M,share=on",
            "-numa", "node,memdev=mem",
            "-pidfile", _runtime(name, ".pid"),
            "-qmp", f"unix:{_arg(_runtime(name, '.qmp'))},server=on,wait=off",
            "-device", "qemu-xhci", "-device", "usb-tablet",
            "-display", DISPLAY]
    # Windows alatt nincs beépített virtio driver, ott hagyományos eszközöket adunk
    # a lemez az első a sorban: üresen a gép a CD-ről indul, telepítés után már a lemezről
    args += ["-drive", f"file={_arg(disk)},format={fmt},if=none,id=hd",
             "-device", ("ide-hd" if windows else "virtio-blk-pci") + ",drive=hd,bootindex=1"]
    if c.get("iso"):
        args += ["-drive", f"file={_arg(c['iso'])},media=cdrom,readonly=on,if=none,id=cd",
                 "-device", "ide-cd,drive=cd,bus=ide.1,bootindex=2"]
    if c.get("uefi"):
        args += ["-drive", f"if=pflash,format=raw,readonly=on,file={CODE}",
                 "-drive", f"if=pflash,format=raw,file={_arg(os.path.join(folder, 'vars.fd'))}"]
    # a virtio-vga a virtio-gpu csomag nélkül összeomlasztja a QEMU-t, ezért mindkettő kell
    virtio = '"virtio-vga"' in devices and '"virtio-gpu-device"' in devices
    args += ["-vga", "none", "-device", "virtio-vga"] if virtio and not windows else ["-vga", "std"]
    if c.get("net"):
        forward = f",hostfwd=tcp:127.0.0.1:{c['port']}-:22" if c.get("port") else ""
        card = "e1000e" if windows else "virtio-net-pci"
        args += ["-netdev", "user,id=n0" + forward, "-device", card + ",netdev=n0"]
    else:
        args += ["-nic", "none"]
    if audio:
        args += ["-audiodev", audio + ",id=a0", "-device", "intel-hda", "-device", "hda-duplex,audiodev=a0"]
    if c.get("fullscreen"):
        args += ["-full-screen"]
    if c.get("share") and os.path.isdir(c["share"]):
        args += ["-chardev", f"socket,id=fs,path={_arg(_runtime(name, '.fs'))}",
                 "-device", "vhost-user-fs-pci,chardev=fs,tag=commander",
                 # a gépben futó systemd ebből magától csatolja a /mnt/kozos alá, semmit nem kell beállítani
                 "-smbios", "type=11,value=io.systemd.credential:fstab.extra="
                            "commander /mnt/kozos virtiofs nofail 0 0"]
    return args


class Machines(QObject):
    @pyqtProperty(str, constant=True)
    def folder(self):
        return ROOT

    @pyqtSlot(result=str)
    def missing(self):
        """A hiányzó csomagok, vagy üres."""
        need = []
        if not shutil.which(QEMU):
            need.append("qemu-system-x86")
        if not shutil.which("qemu-img"):
            need.append("qemu-img")
        if "gtk" not in _probe("-display", "help"):
            need.append("qemu-ui-gtk")
        devices = _probe("-device", "help")
        if '"virtio-vga"' not in devices:
            need.append("qemu-hw-display-virtio-vga")
        if '"virtio-gpu-device"' not in devices:
            need.append("qemu-hw-display-virtio-gpu")
        if "pipewire" not in _probe("-audiodev", "help"):
            need.append("qemu-audio-pipewire")
        if not os.path.exists(VIRTIOFSD):
            need.append("virtiofsd")
        if not os.path.exists(CODE):
            need.append("edk2-ovmf")
        return " ".join(need)

    @pyqtSlot(result="QVariantList")
    def machines(self):
        found = []
        try:
            names = sorted(os.listdir(ROOT), key=str.casefold)
        except OSError:
            return []
        for name in names:
            try:
                c = load(name)
            except (OSError, ValueError):
                continue
            c["name"] = name
            c["running"] = bool(_pid(name))
            found.append(c)
        return found

    @pyqtSlot(str, result="QVariantMap")
    def browse(self, folder):
        """A tallózóhoz: a mappa almappái és .iso fájljai."""
        folder = os.path.abspath(os.path.expanduser(folder or "~"))
        while not os.path.isdir(folder):
            folder = os.path.dirname(folder)
        found = []
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if not e.name.startswith(".") and (e.is_dir() or e.name.lower().endswith(".iso")):
                        found.append({"name": e.name, "path": e.path, "dir": e.is_dir()})
        except OSError:
            pass
        found.sort(key=lambda e: (not e["dir"], e["name"].casefold()))
        if folder != "/":
            found.insert(0, {"name": "..", "path": os.path.dirname(folder), "dir": True})
        return {"folder": folder, "entries": found}

    @pyqtSlot(result="QVariantMap")
    def defaults(self):
        used = {m.get("port") for m in self.machines()}
        port = 2222
        while port in used:
            port += 1
        return {"name": "", "system": "linux", "ram": min(4096, _host_memory() // 2),
                "cpus": max(1, min(4, os.cpu_count() or 1)), "disk": 40, "iso": "", "share": "",
                "net": True, "port": port, "uefi": True, "fullscreen": False}

    @pyqtSlot("QVariantMap", bool, result=str)
    def save(self, values, new):
        try:
            c = {"name": str(values["name"]).strip(), "system": str(values["system"]),
                 "ram": int(values["ram"]), "cpus": int(values["cpus"]), "disk": int(values["disk"]),
                 "port": int(values["port"] or 0),
                 "iso": os.path.expanduser(str(values["iso"]).strip()),
                 "share": os.path.expanduser(str(values["share"]).strip()),
                 "net": bool(values["net"]), "uefi": bool(values["uefi"]),
                 "fullscreen": bool(values["fullscreen"])}
        except (KeyError, ValueError, TypeError):
            return "A számmezőkbe számot írj."
        name = c["name"]
        if not re.fullmatch(r"\w[\w .\-]{0,39}", name):
            return "A név betű vagy szám legyen (szóköz, pont, kötőjel még mehet), legfeljebb 40 karakter."
        if not 512 <= c["ram"] <= _host_memory() - 2048:
            return f"A memória 512 és {_host_memory() - 2048} MB között legyen."
        if not 1 <= c["cpus"] <= (os.cpu_count() or 1):
            return f"A processzormag 1 és {os.cpu_count()} között legyen."
        if not 1 <= c["disk"] <= 2000:
            return "A lemez 1 és 2000 GB között legyen."
        if c["port"] and not 1024 <= c["port"] <= 65535:
            return "Az SSH-port 1024 és 65535 között legyen (vagy 0: nincs)."
        if c["iso"] and not os.path.isfile(c["iso"]):
            return "Nincs ilyen ISO fájl."
        folder = os.path.join(ROOT, name)
        if new and os.path.exists(folder):
            return "Már van ilyen nevű gép."
        if not c["share"]:
            c["share"] = os.path.join(folder, "kozos")
        try:
            os.makedirs(folder, exist_ok=True)
            os.makedirs(c["share"], exist_ok=True)
            disk = os.path.join(folder, "disk.qcow2")
            if not os.path.exists(disk):
                subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disk, f"{c['disk']}G"],
                               check=True, capture_output=True, timeout=60)
            if c["uefi"] and not os.path.exists(os.path.join(folder, "vars.fd")):
                shutil.copyfile(VARS, os.path.join(folder, "vars.fd"))
            with open(os.path.join(folder, "vm.json"), "w", encoding="utf-8") as f:
                json.dump(c, f, indent=1, ensure_ascii=False)
        except (OSError, subprocess.SubprocessError) as e:
            detail = getattr(e, "stderr", b"") or b""
            if new:     # a félbemaradt gépből ne maradjon szemét
                for leftover in ("disk.qcow2", "vars.fd"):
                    try:
                        os.remove(os.path.join(folder, leftover))
                    except OSError:
                        pass
            return "Nem sikerült létrehozni: " + (detail.decode(errors="replace").strip() or str(e))
        return ""

    @pyqtSlot(str, result=str)
    def start(self, name):
        if _pid(name):
            return "Ez a gép már fut."
        log = os.path.join(ROOT, name, "qemu.log")
        try:
            c = load(name)
            c["name"] = name
            if c.get("iso") and not os.path.isfile(c["iso"]):
                return "Eltűnt az ISO fájl, javítsd a beállításokban: " + c["iso"]
            audio = "pipewire" if "pipewire" in _probe("-audiodev", "help") else ""
            args = command(c, _probe("-device", "help"), audio)
            with open(log, "w", encoding="utf-8") as out:
                if "vhost-user-fs-pci,chardev=fs,tag=commander" in args:
                    sock = _runtime(name, ".fs")
                    if os.path.exists(sock):
                        os.remove(sock)
                    helper = subprocess.Popen(
                        [VIRTIOFSD, "--socket-path=" + sock, "--shared-dir=" + c["share"]],
                        stdout=out, stderr=out, start_new_session=True)
                    for _ in range(50):
                        if os.path.exists(sock) or helper.poll() is not None:
                            break
                        time.sleep(0.05)
                qemu = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                        start_new_session=True)
            if _answers(name, qemu):
                return ""
            try:
                qemu.wait(20)           # összeomlásnál a memóriakép mentése eltarthat
            except subprocess.TimeoutExpired:
                return "A gép nem válaszol. Nézd meg: " + log
            with open(log, encoding="utf-8", errors="replace") as f:
                detail = "".join(l for l in f.readlines() if "virtiofsd" not in l)[-600:]
            reason = "a QEMU összeomlott" if qemu.returncode < 0 else detail
            return "A gép nem indult el: " + reason
        except (OSError, ValueError, KeyError) as e:
            return str(e)

    @pyqtSlot(str, result=str)
    def shutdown(self, name):
        """Szabályos leállítás: mintha a gép bekapcsológombját nyomnád meg."""
        if not _pid(name):
            return ""
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(3)
                s.connect(_runtime(name, ".qmp"))
                stream = s.makefile("rw")
                stream.readline()
                for request in ("qmp_capabilities", "system_powerdown"):
                    stream.write(json.dumps({"execute": request}) + "\n")
                    stream.flush()
                    stream.readline()
        except OSError as e:
            return str(e)
        return ""

    @pyqtSlot(str)
    def kill(self, name):
        pid = _pid(name)
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

    @pyqtSlot(str, result=str)
    def remove(self, name):
        if _pid(name):
            return "Előbb állítsd le a gépet."
        ok, _ = QFile.moveToTrash(os.path.join(ROOT, name))
        return "" if ok else "Nem tehető a Kukába."
