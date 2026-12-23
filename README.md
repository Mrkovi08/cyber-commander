# Cyber Commander

![Cyber Commander](docs/screenshot.png)

[English](#english) · [Magyar](#magyar)

## English

A dual-pane file manager for Linux with a subtle cyberpunk look, written in Python (PyQt6 + QML).
Files open in the opposite panel, inside the app.

> The user interface is currently **Hungarian only**.

### Features

- Two panels with keyboard-driven file operations: copy, move, rename, new folder/file, trash
- Built-in image viewer, text editor with syntax highlighting, video and audio player
- Archives open like folders; zip/jar/cbz/mcpack files can be edited, 7z/rar/tar are read-only
- Pack to `.zip`, `.7z`, `.tar.gz` (Alt+F5), unpack (Alt+F9)
- System info header (CPU, temperature, memory, disk, battery)

### Requirements

Python 3, PyQt6, Qt 6.8 or newer (QtQuick Controls, QtMultimedia), `xdg-utils`, and `7z` for 7z/rar.

- Arch: `sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-multimedia qt6-multimedia-ffmpeg qt6-svg 7zip xdg-utils`
- Debian 13+ / Ubuntu 26.04+: `sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtmultimedia 7zip xdg-utils`

Developed and tested on an Arch-based system. The Debian/Ubuntu instructions have not been tested on a real system yet.

### Fedora / Nobara (RPM)

Download the `.rpm` from the [latest release](https://github.com/Mrkovi08/cyber-commander/releases/latest) (Fedora 41 or newer), then:

```bash
sudo dnf install ./cyber-commander-1.1.0-1.noarch.rpm
```

### openSUSE Tumbleweed (RPM)

Download the `.suse.noarch.rpm` from the [latest release](https://github.com/Mrkovi08/cyber-commander/releases/latest), then:

```bash
sudo zypper install --allow-unsigned-rpm ./cyber-commander-1.1.0-1.suse.noarch.rpm
```

### Install (current user, no root)

```bash
git clone https://github.com/Mrkovi08/cyber-commander.git
cd cyber-commander
./install.sh          # update: run it again
./install.sh torles   # uninstall
```

Then start **Cyber Commander** from your app launcher, or run `cyber-commander` (needs `~/.local/bin` in `PATH`).

`./csomag.py` builds a `.deb` and an Arch package.

### Keys

| Key | Action |
|---|---|
| Tab / Enter / Esc | switch panel / open in other panel / close viewer |
| F2, F3, F4 | rename, view, edit |
| F5, F6, F7, F8 | copy, move, new folder, trash |
| Alt+F5, Alt+F9 | pack, unpack |
| Ctrl+L, Ctrl+H, Ctrl+U | edit path, hidden files, swap panels |
| F1 | help |

---

## Magyar

Kétpaneles fájlkezelő Linuxra, visszafogott cyberpunk kinézettel, Pythonban írva (PyQt6 + QML).
A fájlok a túloldali panelen, az appon belül nyílnak meg.

### Mit tud

- Két panel, billentyűzetről vezérelhető fájlműveletek: másolás, mozgatás, átnevezés, új mappa/fájl, Kuka
- Beépített képnéző, szövegszerkesztő kódszínezéssel, videó- és zenelejátszó
- A tömörített fájlok mappaként nyílnak meg; a zip/jar/cbz/mcpack szerkeszthető, a 7z/rar/tar csak olvasható
- Becsomagolás `.zip`, `.7z`, `.tar.gz` formátumba (Alt+F5), kicsomagolás (Alt+F9)
- Rendszerinfó a fejlécben (CPU, hőfok, memória, lemez, akku)

### Követelmények

Python 3, PyQt6, legalább Qt 6.8 (QtQuick Controls, QtMultimedia), `xdg-utils`, a 7z/rar fájlokhoz `7z`.

- Arch: `sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-multimedia qt6-multimedia-ffmpeg qt6-svg 7zip xdg-utils`
- Debian 13+ / Ubuntu 26.04+: `sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtmultimedia 7zip xdg-utils`

Arch alapú rendszeren készült és ott van tesztelve. A Debian/Ubuntu leírást valódi rendszeren még nem próbáltuk ki.

### Fedora / Nobara (RPM)

Töltsd le az `.rpm` fájlt a [legfrissebb kiadásból](https://github.com/Mrkovi08/cyber-commander/releases/latest) (Fedora 41 vagy újabb), majd:

```bash
sudo dnf install ./cyber-commander-1.1.0-1.noarch.rpm
```

### openSUSE Tumbleweed (RPM)

Töltsd le a `.suse.noarch.rpm` fájlt a [legfrissebb kiadásból](https://github.com/Mrkovi08/cyber-commander/releases/latest), majd:

```bash
sudo zypper install --allow-unsigned-rpm ./cyber-commander-1.1.0-1.suse.noarch.rpm
```

### Telepítés (saját felhasználóhoz, sudo nélkül)

```bash
git clone https://github.com/Mrkovi08/cyber-commander.git
cd cyber-commander
./install.sh          # frissítés: futtasd újra
./install.sh torles   # eltávolítás
```

Indítás az alkalmazásindítóból: **Cyber Commander**, vagy terminálból: `cyber-commander` (ehhez a `~/.local/bin` legyen a `PATH`-ban).

A `./csomag.py` `.deb` és Arch csomagot készít.

A billentyűket lásd a fenti táblázatban, vagy az appban: F1.

## License / Licenc

MIT, see [LICENSE](LICENSE).
