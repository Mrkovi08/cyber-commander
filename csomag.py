#!/usr/bin/env python3
"""Terjeszthető csomagok: .deb, Arch .pkg.tar.zst, útmutató, egy zipben (sudo nem kell).

Használat: ./csomag.py [célmappa]        (alapból ~/Dokumentumok)
           ./csomag.py --rpm célmappa    csak a Fedora .rpm
           ./csomag.py --rpm-suse célmappa     csak az openSUSE .rpm
"""
import gzip
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

NAME, VERSION = "cyber-commander", "1.2.0"
HERE = Path(__file__).resolve().parent

DESKTOP = """[Desktop Entry]
Type=Application
Name=Cyber Commander
GenericName=Fájlkezelő
Comment=Kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel
Exec=cyber-commander
Icon=cyber-commander
Terminal=false
Categories=System;FileTools;FileManager;
Keywords=commander;fájl;file;manager;
StartupWMClass=cyber-commander
"""

LAUNCHER = '#!/bin/sh\nexec /usr/bin/python3 /usr/share/cyber-commander/main.py "$@"\n'

DEB_DEPENDS = ("python3, python3-pyqt6 (>= 6.8), python3-pyqt6.qtqml, python3-pyqt6.qtquick, "
               "qml6-module-qtquick, qml6-module-qtquick-controls, qml6-module-qtquick-layouts, "
               "qml6-module-qtmultimedia, xdg-utils")

PKGBUILD = f"""pkgname={NAME}
pkgver={VERSION}
pkgrel=1
pkgdesc="Kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel"
arch=('any')
license=('MIT')
depends=('python' 'python-pyqt6' 'qt6-declarative' 'qt6-multimedia' 'qt6-multimedia-ffmpeg' 'qt6-svg' 'xdg-utils' '7zip')
optdepends=('qt6-wayland: natív Wayland ablak'
            'gvfs: SFTP/FTP szerverek'
            'bluez-obex: küldés telefonra Bluetoothon'
            'qemu-desktop: virtuális gépek'
            'qemu-img: virtuális gépek lemeze'
            'virtiofsd: közös mappa a virtuális géppel'
            'edk2-ovmf: UEFI a virtuális gépekben')
options=('!strip' '!debug')

package() {{
    cp -a "$startdir/root/usr" "$pkgdir/"
}}
"""


# Fedora csomagnevek
SPEC = f"""Name: {NAME}
Version: {VERSION}
Release: 1
Summary: Kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel
License: MIT
URL: https://github.com/Mrkovi08/cyber-commander
BuildArch: noarch
AutoReqProv: no
Requires: python3, python3-pyqt6, qt6-qtdeclarative, qt6-qtmultimedia, qt6-qtsvg, xdg-utils
Recommends: qt6-qtwayland, 7zip

%description
Kétpaneles fájlkezelő a túloldali panelen megjelenő kép-, szöveg- és videónézővel.

%install
mkdir -p %{{buildroot}}
cp -a %{{stage}}/usr %{{buildroot}}/

%files
/usr/bin/{NAME}
/usr/share/{NAME}
/usr/share/applications/{NAME}.desktop
/usr/share/icons/hicolor/scalable/apps/{NAME}.svg
/usr/share/licenses/{NAME}
/usr/share/doc/{NAME}
"""


def suse_spec():
    """Ugyanaz, mint a Fedoráé, openSUSE Tumbleweed csomagnevekkel."""
    return (SPEC.replace("Release: 1\n", "Release: 1.suse\n")
            .replace("python3-pyqt6, qt6-qtdeclarative, qt6-qtmultimedia, qt6-qtsvg",
                     "python3-PyQt6, qt6-declarative-imports, qt6-multimedia-imports, libQt6Svg6")
            .replace("qt6-qtwayland", "qt6-wayland"))


def build_rpm(dest, spec=SPEC):
    """Csak az RPM; rpmbuild kell hozzá, ezért a GitHub futtatja."""
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stage(tmp / "root")
        (tmp / "cyber.spec").write_text(spec, encoding="utf-8")
        subprocess.run(["rpmbuild", "-bb", "--target", "noarch",
                        "--define", f"_topdir {tmp / 'rpm'}", "--define", f"_rpmdir {dest}",
                        "--define", f"stage {tmp / 'root'}", "--define", "__os_install_post %{nil}",
                        "--define", "_build_name_fmt %%{NAME}-%%{VERSION}-%%{RELEASE}.%%{ARCH}.rpm",
                        str(tmp / "cyber.spec")], check=True)


def guide(deb, pkg):
    return f"""CYBER COMMANDER {VERSION} – TELEPÍTÉSI ÚTMUTATÓ
=======================================

Kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel.

Melyik fájl kell neked?
  * Arch Linux, CachyOS, EndeavourOS, Manjaro, RaveOS  ->  {pkg}
  * Debian, Ubuntu, Linux Mint és rokonaik              ->  {deb}

Először csomagold ki a zipet, majd nyiss terminált abban a mappában, ahová
kicsomagoltad (a legtöbb fájlkezelőben: jobb kattintás -> "Terminál megnyitása itt").


ARCH LINUX ÉS ROKONAI
---------------------
1. Frissítsd a rendszert:
       sudo pacman -Syu
2. Telepítsd a csomagot (a szükséges programokat magától felteszi):
       sudo pacman -U ./{pkg}
3. A kérdésekre válaszolj "y"-t (vagy csak nyomj Entert).

Eltávolítás:
       sudo pacman -R {NAME}


DEBIAN / UBUNTU / MINT
----------------------
Legalább Debian 13 (trixie) vagy Ubuntu 26.04 kell. Régebbin (pl. Ubuntu 24.04,
Linux Mint 22) túl régi a Qt, ott a telepítő függőségi hibát ír.

1. Frissítsd a csomaglistát:
       sudo apt update
2. Telepítsd (a ./ a fájlnév elején fontos!):
       sudo apt install ./{deb}
3. A kérdésre válaszolj "y"-t.

Eltávolítás:
       sudo apt remove {NAME}


INDÍTÁS
-------
Az alkalmazásindítóban keresd a "Cyber Commander"-t, vagy írd a terminálba:
       cyber-commander
Indíthatod két mappával is (bal és jobb panel):
       cyber-commander ~/Letöltések ~/Képek
A súgó az appban: F1

Tömörített fájlok: Enter egy zipen megnyitja a másik oldalon, mint egy mappát.
Alt+F5 becsomagol, Alt+F9 kicsomagol. Szerkeszteni a zip/jar fájlokat lehet,
a 7z, rar és tar csak olvasható.


HA VALAMI NEM MEGY
------------------
* "sudo: ... nincs a sudoers fájlban": kérd meg a gép rendszergazdáját.
* Nem indul el: futtasd terminálból (cyber-commander), és küldd el, amit kiír.
* A videó nem játszik le (Debian/Ubuntu):
       sudo apt install ffmpeg

A sudo jelszó gépelése közben nem látszik semmi, ez így normális.
"""


def guide_en(deb, pkg):
    return f"""CYBER COMMANDER {VERSION} - INSTALLATION
=====================================

A dual-pane file manager with built-in image, text and video viewers.
Note: the user interface is in Hungarian.

Which file do you need?
  * Arch Linux, CachyOS, EndeavourOS, Manjaro  ->  {pkg}
  * Debian, Ubuntu and relatives               ->  {deb}

Unzip the download first, then open a terminal in that folder.

ARCH LINUX
    sudo pacman -Syu
    sudo pacman -U ./{pkg}
  Remove:  sudo pacman -R {NAME}

DEBIAN / UBUNTU
  Needs Debian 13 or Ubuntu 26.04 or newer (older releases have a too old Qt).
    sudo apt update
    sudo apt install ./{deb}
  Remove:  sudo apt remove {NAME}

START
  Find "Cyber Commander" in your app launcher, or run: cyber-commander
  Help inside the app: F1
"""


def stage(root):
    share = root / "usr/share" / NAME
    for folder in (share / "ui", root / "usr/bin", root / "usr/share/applications",
                   root / "usr/share/icons/hicolor/scalable/apps"):
        folder.mkdir(parents=True, exist_ok=True)
    for f in ("main.py", "archive.py", "fsmodel.py", "fileops.py", "highlight.py", "search.py", "renamer.py", "compare.py", "net.py", "bluetooth.py", "vm.py",
              "cyber-commander.svg"):
        shutil.copy(HERE / f, share / f)
    for f in [*(HERE / "ui").glob("*.qml"), HERE / "ui/qmldir"]:
        shutil.copy(f, share / "ui" / f.name)
    shutil.copy(HERE / "cyber-commander.svg", root / "usr/share/icons/hicolor/scalable/apps")
    (root / "usr/share/applications/cyber-commander.desktop").write_text(DESKTOP, encoding="utf-8")
    (root / "usr/bin" / NAME).write_text(LAUNCHER)
    for doc in (root / "usr/share/licenses" / NAME / "LICENSE",
                root / "usr/share/doc" / NAME / "copyright"):
        doc.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(HERE / "LICENSE", doc)
    for p in root.rglob("*"):
        p.chmod(0o755 if p.is_dir() or p.parent.name == "bin" else 0o644)


def tar_gz(entries):
    """entries: (név az archívumban, forrás útvonal vagy bytes); minden root tulajdonú."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name, source in entries:
            info = tarfile.TarInfo(name)
            info.uname = info.gname = "root"
            if isinstance(source, bytes):
                info.size, info.mode = len(source), 0o644
                tar.addfile(info, io.BytesIO(source))
                continue
            info.mode = source.stat().st_mode & 0o777
            if source.is_dir():
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            else:
                info.size = source.stat().st_size
                with source.open("rb") as f:
                    tar.addfile(info, f)
    return gzip.compress(raw.getvalue(), mtime=0)


def build_deb(root, target):
    paths = sorted(root.rglob("*"))
    files = [p for p in paths if p.is_file()]
    size = sum(p.stat().st_size for p in files) // 1024 + 1
    control = f"""Package: {NAME}
Version: {VERSION}
Architecture: all
Maintainer: Cyber Commander <noreply@localhost>
Installed-Size: {size}
Depends: {DEB_DEPENDS}
Recommends: qt6-wayland, qt6-svg-plugins, 7zip
Section: utils
Priority: optional
Description: Ketpaneles fajlkezelo beepitett nezokkel
 Kep-, szoveg- es videonezo a tuloldali panelen.
"""
    sums = "".join(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.relative_to(root)}\n"
                   for p in files)
    members = (("debian-binary", b"2.0\n"),
               ("control.tar.gz", tar_gz([("./control", control.encode()),
                                          ("./md5sums", sums.encode())])),
               ("data.tar.gz", tar_gz([(f"./{p.relative_to(root)}", p) for p in paths])))
    with target.open("wb") as out:      # ar formátum
        out.write(b"!<arch>\n")
        for name, data in members:
            out.write(f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
            out.write(data + (b"\n" if len(data) % 2 else b""))


def main():
    if sys.argv[1:2] in (["--rpm"], ["--rpm-suse"]):
        build_rpm(sys.argv[2], suse_spec() if sys.argv[1] == "--rpm-suse" else SPEC)
        return
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Dokumentumok")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stage(tmp / "root")
        deb = tmp / f"{NAME}_{VERSION}_all.deb"
        build_deb(tmp / "root", deb)
        (tmp / "PKGBUILD").write_text(PKGBUILD, encoding="utf-8")
        subprocess.run(["makepkg", "--force", "--nodeps"], cwd=tmp, check=True,
                       env={**os.environ, "PKGEXT": ".pkg.tar.zst", "PKGDEST": str(tmp),
                            "BUILDDIR": str(tmp / "build")})
        pkg = tmp / f"{NAME}-{VERSION}-1-any.pkg.tar.zst"
        text = guide(deb.name, pkg.name)
        dest.mkdir(parents=True, exist_ok=True)
        archive = dest / f"{NAME}-{VERSION}-telepito.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for f in (deb, pkg):
                z.write(f, f"{NAME}-{VERSION}/{f.name}")
            z.writestr(f"{NAME}-{VERSION}/TELEPITES.txt", text)
            z.write(HERE / "LICENSE", f"{NAME}-{VERSION}/LICENSE")
            z.writestr(f"{NAME}-{VERSION}/INSTALL.txt", guide_en(deb.name, pkg.name))
        (dest / f"{NAME}-TELEPITES.txt").write_text(text, encoding="utf-8")
        print(archive)


if __name__ == "__main__":
    main()
