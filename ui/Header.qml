import QtQuick
import QtQuick.Layouts
import "."

// Felső sáv: az app neve és a funkciógombok.
Rectangle {
    id: root
    property var win
    implicitHeight: Math.max(64, tools.implicitHeight + 24)
    radius: 14
    color: Theme.surface
    border.color: Theme.line

    RowLayout {
        anchors { fill: parent; leftMargin: 22; rightMargin: 14 }
        spacing: 26

        // név
        Item {
            implicitWidth: title.implicitWidth + 36
            implicitHeight: 40
            Rectangle {
                anchors.fill: parent
                antialiasing: true
                color: "#e8283c"
                border.color: "#ff7480"
                transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -0.35, 0, 7,  0, 1, 0, 0,  0, 0, 1, 0,  0, 0, 0, 1) }
            }
            Text { id: title; anchors.centerIn: parent; text: "CYBER COMMANDER"; color: "#ffffff"; font.pixelSize: 19; font.weight: Font.Black; font.italic: true; font.letterSpacing: 2 }
        }

        Flow {
            id: tools
            Layout.fillWidth: true
            layoutDirection: Qt.RightToLeft     // jobbra zárva, ezért fordított sorrend
            spacing: 6
            NButton { hint: "Ctrl+I"; label: "Fordít"; onClicked: root.win.invertMarks() }
            NButton { hint: "Ctrl+⇧J"; label: "Levesz"; onClicked: root.win.markPattern(false) }
            NButton { hint: "Ctrl+J"; label: "Jelöl"; onClicked: root.win.markPattern(true) }
            NButton { hint: "Ctrl+W"; label: "Fül bezár"; onClicked: root.win.closeTab() }
            NButton { hint: "Ctrl+T"; label: "Új fül"; onClicked: root.win.newTab() }
            NButton { hint: "Ctrl+M"; label: "Átnevez*"; onClicked: root.win.multiRename() }
            NButton { hint: "Alt+F7"; label: "Keres"; onClicked: root.win.find() }
            NButton { hint: "Ctrl+G"; label: "Gépek"; onClicked: root.win.showMachines() }
            NButton { hint: "Ctrl+B"; label: "Telefonra"; onClicked: root.win.sendPhone() }
            NButton { hint: "Ctrl+N"; label: "Hálózat"; onClicked: root.win.connectServer() }
            NButton { hint: "⇧F3"; label: "Fájlok ≠"; onClicked: root.win.compareFiles() }
            NButton { hint: "⇧F2"; label: "Mappák ≠"; onClicked: root.win.compareFolders() }
            NButton { hint: "Ctrl+D"; label: "★ Kedvenc"; onClicked: root.win.favorite() }
            NButton { hint: "Alt+→"; label: "Előre"; onClicked: root.win.forward() }
            NButton { hint: "Alt+←"; label: "Vissza"; onClicked: root.win.back() }
        }
    }
}
