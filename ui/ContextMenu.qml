import QtQuick
import QtQuick.Controls.Basic
import "."

// Jobbklikk menü a fájllistán.
Menu {
    id: root
    property var win
    property bool hasItem: false
    property var item: ({})
    property bool canPaste: false
    property bool favorite: false
    property string favoritePath: ""

    function show(on) {
        const s = win.source()
        hasItem = on
        item = on ? s.list.currentItem_() : ({})
        canPaste = backend.canPaste()
        favoritePath = item.isDir ? item.path : s.model.path
        favorite = backend.isFavorite(favoritePath)
        popup()
    }

    padding: 4
    background: Rectangle { implicitWidth: 250; color: Theme.surface; border.color: Theme.tint(Theme.cyan, 0.6); radius: Theme.classic ? 0 : 8 }

    component Entry: MenuItem {
        id: entry
        property string keys
        property bool shown: true
        visible: shown
        height: shown ? (Theme.classic ? 23 : 28) : 0
        contentItem: Item {
            Text { anchors { left: parent.left; leftMargin: 4; verticalCenter: parent.verticalCenter } text: entry.text; color: entry.enabled ? Theme.text : Theme.dim; font.pixelSize: 13 }
            Text { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } text: entry.keys; color: Theme.dim; font.pixelSize: 11 }
        }
        background: Rectangle { color: entry.highlighted ? Theme.tint(Theme.cyan, 0.2) : "transparent"; radius: Theme.classic ? 0 : 5 }
    }
    component Line: MenuSeparator {
        property bool shown: true
        visible: shown
        height: shown ? 7 : 0
        contentItem: Rectangle { implicitHeight: 1; color: Theme.line }
    }

    Entry { shown: root.hasItem; text: "Megnyitás a túloldalon"; keys: "Enter"; onTriggered: root.win.activate(root.win.source(), root.item) }
    Entry { shown: root.hasItem && !root.item.isDir; text: "Megnyitás külső appal"; keys: "Ctrl+Enter"; onTriggered: backend.openExternal(root.item.path) }
    Entry { shown: root.hasItem && !root.item.isDir; text: "Szerkesztés"; keys: "F4"; onTriggered: root.win.view(true) }
    Line { shown: root.hasItem }
    Entry { shown: root.hasItem; text: "Kivágás"; keys: "Ctrl+X"; onTriggered: root.win.clip(true) }
    Entry { shown: root.hasItem; text: "Másolás vágólapra"; keys: "Ctrl+C"; onTriggered: root.win.clip(false) }
    Entry { text: "Beillesztés"; keys: "Ctrl+V"; enabled: root.canPaste; onTriggered: root.win.paste() }
    Entry { shown: root.hasItem; text: "Útvonal másolása"; onTriggered: root.win.copyPaths() }
    Line {}
    Entry { shown: root.hasItem; text: "Átnevezés"; keys: "F2"; onTriggered: root.win.rename() }
    Entry { shown: root.hasItem; text: "Másolás a túloldalra"; keys: "F5"; onTriggered: root.win.transfer(false) }
    Entry { shown: root.hasItem; text: "Mozgatás a túloldalra"; keys: "F6"; onTriggered: root.win.transfer(true) }
    Entry { shown: root.hasItem && !root.item.isDir; text: "Küldés telefonra (Bluetooth)"; keys: "Ctrl+B"; onTriggered: root.win.sendPhone() }
    Entry { shown: root.hasItem; text: "Becsomagolás"; keys: "Alt+F5"; onTriggered: root.win.pack() }
    Entry { shown: root.hasItem && root.item.kind === "archive"; text: "Kicsomagolás"; keys: "Alt+F9"; onTriggered: root.win.unpack() }
    Entry { text: "Új mappa"; keys: "F7"; onTriggered: root.win.create(true) }
    Entry { text: "Új fájl"; keys: "Shift+F4"; onTriggered: root.win.create(false) }
    Line {}
    Entry { text: root.favorite ? "Kivétel a kedvencekből" : "Mappa a kedvencek közé"; keys: "Ctrl+D"; onTriggered: root.win.favorite(root.favoritePath) }
    Entry { text: "Tulajdonságok"; keys: "Alt+Enter"; onTriggered: root.win.properties() }
    Entry { shown: root.hasItem; text: "Kukába"; keys: "F8"; onTriggered: root.win.remove(false) }
}
