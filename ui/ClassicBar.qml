import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Klasszikus nézet: menüsor és eszközsor.
ColumnLayout {
    id: root
    property var win
    spacing: 0

    component Tool: Rectangle {
        property string label
        property string tip
        signal clicked()
        implicitWidth: Math.max(28, caption.implicitWidth + 14); implicitHeight: 26
        color: area.pressed ? Theme.line : area.containsMouse ? "#ffffff" : "transparent"
        border.color: area.containsMouse ? Theme.line : "transparent"
        Text { id: caption; anchors.centerIn: parent; text: parent.label; color: Theme.text; font.pixelSize: 13 }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: parent.clicked() }
        ToolTip.visible: area.containsMouse; ToolTip.delay: 500; ToolTip.text: tip
    }
    component Sep: Rectangle { implicitWidth: 1; implicitHeight: 20; color: Theme.line }

    function sort(key) { const s = win.source(); s.model.sortBy(key); win.refocus() }
    function markAll(on) { win.source().model.markAll(on); win.refocus() }
    function swap() { const a = leftModel.path; leftModel.open(rightModel.path); rightModel.open(a); win.refocus() }
    function same() { const s = win.source(); win.other(s).model.open(s.model.path); win.refocus() }
    function hidden() { win.source().model.toggleHidden(); win.refocus() }

    MenuBar {
        Layout.fillWidth: true
        background: Rectangle { color: "#ece9e2" }
        palette { window: "#ece9e2"; windowText: "#000000"; text: "#000000"; buttonText: "#000000"; highlight: "#0a246a"; highlightedText: "#ffffff" }
        Menu {
            title: "Fájlok"
            Action { text: "Nézet  (F3)"; onTriggered: root.win.view(false) }
            Action { text: "Szerkesztés  (F4)"; onTriggered: root.win.view(true) }
            Action { text: "Átnevezés  (F2)"; onTriggered: root.win.rename() }
            Action { text: "Tömörítés  (Alt+F5)"; onTriggered: root.win.pack() }
            Action { text: "Kibontás  (Alt+F9)"; onTriggered: root.win.unpack() }
            Action { text: "Csoportos átnevezés  (Ctrl+M)"; onTriggered: root.win.multiRename() }
            Action { text: "Tulajdonságok  (Alt+Enter)"; onTriggered: root.win.properties() }
            Action { text: "Kilépés  (F10)"; onTriggered: root.win.close() }
        }
        Menu {
            title: "Kijelölés"
            Action { text: "Mindet kijelöl  (Ctrl+A)"; onTriggered: root.markAll(true) }
            Action { text: "Kijelölés törlése"; onTriggered: root.markAll(false) }
            Action { text: "Kijelölés minta szerint  (Ctrl+J)"; onTriggered: root.win.markPattern(true) }
            Action { text: "Megszüntetés minta szerint  (Ctrl+Shift+J)"; onTriggered: root.win.markPattern(false) }
            Action { text: "Kijelölés megfordítása  (Ctrl+I)"; onTriggered: root.win.invertMarks() }
        }
        Menu {
            title: "Parancsok"
            Action { text: "Virtuális gépek  (Ctrl+G)"; onTriggered: root.win.showMachines() }
            Action { text: "Küldés telefonra (Bluetooth)  (Ctrl+B)"; onTriggered: root.win.sendPhone() }
            Action { text: "Mappák összehasonlítása, szinkron  (Shift+F2)"; onTriggered: root.win.compareFolders() }
            Action { text: "Két fájl összehasonlítása  (Shift+F3)"; onTriggered: root.win.compareFiles() }
            Action { text: "Csatlakozás szerverhez  (Ctrl+N)"; onTriggered: root.win.connectServer() }
            Action { text: "Vissza  (Alt+←)"; onTriggered: root.win.back() }
            Action { text: "Előre  (Alt+→)"; onTriggered: root.win.forward() }
            Action { text: "Kedvenc be/ki  (Ctrl+D)"; onTriggered: root.win.favorite() }
            Action { text: "Keresés  (Alt+F7)"; onTriggered: root.win.find() }
            Action { text: "Új fül  (Ctrl+T)"; onTriggered: root.win.newTab() }
            Action { text: "Fül bezárása  (Ctrl+W)"; onTriggered: root.win.closeTab() }
            Action { text: "Panelek cseréje  (Ctrl+U)"; onTriggered: root.swap() }
            Action { text: "Azonos mappa  (Ctrl+=)"; onTriggered: root.same() }
            Action { text: "Frissítés  (Ctrl+R)"; onTriggered: root.win.refreshBoth() }
        }
        Menu {
            title: "Megjelenítés"
            Action { text: "Rendezés név szerint"; onTriggered: root.sort("name") }
            Action { text: "Rendezés kiterjesztés szerint"; onTriggered: root.sort("ext") }
            Action { text: "Rendezés méret szerint"; onTriggered: root.sort("size") }
            Action { text: "Rendezés dátum szerint"; onTriggered: root.sort("date") }
            Action { text: "Rejtett fájlok  (Ctrl+H)"; onTriggered: root.hidden() }
            Action { text: "Cyber kinézet  (Ctrl+F12)"; onTriggered: backend.toggleClassic() }
        }
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 30
        color: "#ece9e2"
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        RowLayout {
            anchors { fill: parent; leftMargin: 4; rightMargin: 4 }
            spacing: 2
            Tool { label: "←"; tip: "Vissza (Alt+←)"; onClicked: root.win.back() }
            Tool { label: "→"; tip: "Előre (Alt+→)"; onClicked: root.win.forward() }
            Tool { label: "★"; tip: "Kedvenc mappa be/ki (Ctrl+D)"; onClicked: root.win.favorite() }
            Sep {}
            Tool { label: "⟳"; tip: "Frissítés"; onClicked: root.win.refreshBoth() }
            Tool { label: "◌"; tip: "Rejtett fájlok"; onClicked: root.hidden() }
            Sep {}
            Tool { label: "Név"; tip: "Rendezés név szerint"; onClicked: root.sort("name") }
            Tool { label: "Kit."; tip: "Rendezés kiterjesztés szerint"; onClicked: root.sort("ext") }
            Tool { label: "Méret"; tip: "Rendezés méret szerint"; onClicked: root.sort("size") }
            Tool { label: "Dátum"; tip: "Rendezés dátum szerint"; onClicked: root.sort("date") }
            Sep {}
            Tool { label: "⇄"; tip: "Panelek cseréje"; onClicked: root.swap() }
            Tool { label: "="; tip: "Azonos mappa a másik oldalon"; onClicked: root.same() }
            Sep {}
            Tool { label: "🔍"; tip: "Keresés (Alt+F7)"; onClicked: root.win.find() }
            Tool { label: "Átnev.*"; tip: "Csoportos átnevezés (Ctrl+M)"; onClicked: root.win.multiRename() }
            Sep {}
            Tool { label: "+Fül"; tip: "Új fül (Ctrl+T)"; onClicked: root.win.newTab() }
            Tool { label: "−Fül"; tip: "Fül bezárása (Ctrl+W)"; onClicked: root.win.closeTab() }
            Sep {}
            Tool { label: "+Jelöl"; tip: "Kijelölés minta szerint (Ctrl+J)"; onClicked: root.win.markPattern(true) }
            Tool { label: "−Jelöl"; tip: "Kijelölés megszüntetése minta szerint (Ctrl+Shift+J)"; onClicked: root.win.markPattern(false) }
            Tool { label: "Fordít"; tip: "Kijelölés megfordítása (Ctrl+I)"; onClicked: root.win.invertMarks() }
            Sep {}
            Tool { label: "Mappák≠"; tip: "Mappák összehasonlítása, szinkron (Shift+F2)"; onClicked: root.win.compareFolders() }
            Tool { label: "Fájlok≠"; tip: "Két fájl összehasonlítása (Shift+F3)"; onClicked: root.win.compareFiles() }
            Tool { label: "Gépek"; tip: "Virtuális gépek (Ctrl+G)"; onClicked: root.win.showMachines() }
            Tool { label: "Telefonra"; tip: "Küldés telefonra Bluetoothon (Ctrl+B)"; onClicked: root.win.sendPhone() }
            Tool { label: "Hálózat"; tip: "Csatlakozás szerverhez (Ctrl+N)"; onClicked: root.win.connectServer() }
            Sep {}
            Tool { label: "📦"; tip: "Tömörítés (Alt+F5)"; onClicked: root.win.pack() }
            Tool { label: "📂"; tip: "Kibontás (Alt+F9)"; onClicked: root.win.unpack() }
            Item { Layout.fillWidth: true }
            Tool { label: "Cyber"; tip: "Vissza a cyber kinézetre (Ctrl+F12)"; onClicked: backend.toggleClassic() }
        }
    }
}
