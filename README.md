# Cyber Commander

![Cyber Commander](docs/screenshot.png)

[English](#english) · [Magyar](#magyar)

## English

A dual-pane file manager for Linux with a subtle cyberpunk look, written in Python (PyQt6 + QML).
Files open in the opposite panel, inside the app. A light, classic "commander" look is one keypress away (Ctrl+F12).

> The user interface is currently **Hungarian only**.

### Features

- Two panels with **tabs**, keyboard-driven copy, move, rename, new folder/file, trash
- **Background copy queue** with a detailed overwrite dialog (size, date, keep both, only newer)
- Right-click menu, clipboard (Ctrl+C/X/V), back/forward, favorite folders, permissions
- **Search** by name and content, **multi-rename** with live preview, select by pattern, folder sizes
- **Compare and sync folders**, compare two files line by line
- Built-in image viewer, text editor with syntax highlighting, video and audio player
- Archives open like folders; zip/jar/cbz/mcpack files can be edited, 7z/rar/tar are read-only
- Pack to `.zip`, `.7z`, `.tar.gz`, unpack
- **SFTP / FTP / WebDAV** servers (through gvfs)
- **Send files to your phone** over Bluetooth
- **Virtual machines** (QEMU/KVM): create, configure and start them; the shared folder mounts by itself under `/mnt/kozos` in systemd-based Linux guests

### Screenshots

| | |
|---|---|
| ![Classic look](docs/classic.png) Classic look | ![Folder compare](docs/compare.png) Folder compare and sync |
| ![Multi-rename](docs/rename.png) Multi-rename | ![Virtual machines](docs/vm.png) Virtual machines |

> The new features are on the `main` branch. The packages in the latest release are still **1.1.0** and do not have them yet; to get them, install from source.

### Requirements

Python 3, PyQt6, Qt 6.8 or newer (QtQuick Controls, QtMultimedia), `xdg-utils`, and `7z` for 7z/rar.

- Arch: `sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-multimedia qt6-multimedia-ffmpeg qt6-svg 7zip xdg-utils`
- Debian 13+ / Ubuntu 26.04+: `sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtmultimedia 7zip xdg-utils`

Developed and tested on an Arch-based system. The Debian/Ubuntu instructions have not been tested on a real system yet.

### Optional features (Arch package names)

- Servers: `gvfs` (`gvfs-smb` for Windows shares). Not tested against a real server yet.
- Phone: `bluez bluez-utils bluez-obex`, then `sudo systemctl enable --now bluetooth` and pair the phone (e.g. with `blueman`)
- Virtual machines: `qemu-system-x86 qemu-img qemu-ui-gtk qemu-hw-display-virtio-vga qemu-hw-display-virtio-gpu qemu-audio-pipewire virtiofsd edk2-ovmf`. The paths used are Arch's, so this part is unlikely to work on other distributions yet.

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
| Ctrl+T, Ctrl+W, Ctrl+Tab | new, close, next tab |
| Alt+←/→, Ctrl+D | back/forward, favorite folder |
| Ctrl+C/X/V, Alt+Enter | clipboard, properties |
| Alt+F7, Ctrl+M | search, multi-rename |
| Space | select (folders: also show size) |
| Num + − *, Ctrl+J, Ctrl+Shift+J, Ctrl+I | select / unselect by pattern, invert |
| Shift+F2, Shift+F3 | compare folders, compare files |
| Ctrl+N, Ctrl+B, Ctrl+G | servers, send to phone, virtual machines |
| Ctrl+L, Ctrl+H, Ctrl+U | edit path, hidden files, swap panels |
| Ctrl+F12, F1 | classic look, help |

---

## Magyar

Kétpaneles fájlkezelő Linuxra, visszafogott cyberpunk kinézettel, Pythonban írva (PyQt6 + QML).
A fájlok a túloldali panelen, az appon belül nyílnak meg. Egy gombnyomásra (Ctrl+F12) világos, klasszikus „commander” kinézetre vált.

### Mit tud

- Két panel **fülekkel**, billentyűzetről vezérelhető másolás, mozgatás, átnevezés, új mappa/fájl, Kuka
- **Háttérben másolás** sorban állással, részletes felülírás-kérdéssel (méret, dátum, mindkettő marad, csak a frissebb)
- Jobbklikk menü, vágólap (Ctrl+C/X/V), vissza/előre, kedvenc mappák, jogosultságok
- **Keresés** név és tartalom szerint, **csoportos átnevezés** élő előnézettel, kijelölés minta szerint, mappaméret
- **Mappák összehasonlítása és szinkronizálása**, két fájl soronkénti összevetése
- Beépített képnéző, szövegszerkesztő kódszínezéssel, videó- és zenelejátszó
- A tömörített fájlok mappaként nyílnak meg; a zip/jar/cbz/mcpack szerkeszthető, a 7z/rar/tar csak olvasható
- Becsomagolás `.zip`, `.7z`, `.tar.gz` formátumba, kicsomagolás
- **SFTP / FTP / WebDAV** szerverek (gvfs-en keresztül)
- **Fájlküldés a telefonra** Bluetoothon
- **Virtuális gépek** (QEMU/KVM): létrehozás, beállítás, indítás; a közös mappa a systemd-s Linux vendégekben magától megjelenik a `/mnt/kozos` alatt

A képernyőképeket lásd [fent](#screenshots).

> Az új funkciók a `main` ágon vannak. A legfrissebb kiadás csomagjai még **1.1.0**-sak, ezek még nincsenek bennük; a forrásból telepítve megkapod őket.

### Követelmények

Python 3, PyQt6, legalább Qt 6.8 (QtQuick Controls, QtMultimedia), `xdg-utils`, a 7z/rar fájlokhoz `7z`.

- Arch: `sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-multimedia qt6-multimedia-ffmpeg qt6-svg 7zip xdg-utils`
- Debian 13+ / Ubuntu 26.04+: `sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtmultimedia 7zip xdg-utils`

Arch alapú rendszeren készült és ott van tesztelve. A Debian/Ubuntu leírást valódi rendszeren még nem próbáltuk ki.

### Külön csomagot igénylő funkciók (Arch csomagnevek)

- Szerverek: `gvfs` (Windows megosztáshoz `gvfs-smb`). Valódi szerverrel még nem próbáltuk.
- Telefon: `bluez bluez-utils bluez-obex`, majd `sudo systemctl enable --now bluetooth`, és párosítsd a telefont (pl. `blueman`-nal)
- Virtuális gépek: `qemu-system-x86 qemu-img qemu-ui-gtk qemu-hw-display-virtio-vga qemu-hw-display-virtio-gpu qemu-audio-pipewire virtiofsd edk2-ovmf`. Az Arch útvonalait használja, ezért más disztrón ez a rész valószínűleg még nem működik.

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
