#!/bin/sh
# Telepítés a saját felhasználóhoz (sudo nem kell). Eltávolítás: ./install.sh torles
set -e
cd "$(dirname "$0")"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
dest="$data/cyber-commander"
desktop="$data/applications/cyber-commander.desktop"
icon="$data/icons/hicolor/scalable/apps/cyber-commander.svg"
bin="$HOME/.local/bin/cyber-commander"

if [ "$1" = "torles" ]; then
    rm -rf "$dest"
    rm -f "$desktop" "$icon" "$bin"
    echo "Eltávolítva (a beállítások megmaradtak: ~/.config/cyber-commander)."
    exit 0
fi

mkdir -p "$dest/ui" "$data/applications" "$(dirname "$icon")" "$HOME/.local/bin"
cp main.py archive.py fsmodel.py fileops.py highlight.py search.py renamer.py compare.py net.py bluetooth.py vm.py cyber-commander.svg "$dest/"
cp ui/*.qml ui/qmldir "$dest/ui/"
cp cyber-commander.svg "$icon"
printf '#!/bin/sh\nexec /usr/bin/python3 "%s/main.py" "$@"\n' "$dest" > "$bin"
chmod +x "$bin"
cat > "$desktop" <<EOD
[Desktop Entry]
Type=Application
Name=Cyber Commander
GenericName=Fájlkezelő
Comment=Kétpaneles fájlkezelő beépített kép-, szöveg- és videónézővel
Exec="$bin"
Icon=cyber-commander
Terminal=false
Categories=System;FileTools;FileManager;
Keywords=commander;fájl;file;manager;
StartupWMClass=cyber-commander
EOD
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" || true
echo "Telepítve. Indítás: az alkalmazásindítóból a 'Cyber Commander', vagy: cyber-commander"
