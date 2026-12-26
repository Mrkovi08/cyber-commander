import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Két fájl eltérései (Shift+F3).
FocusScope {
    id: root
    visible: false
    property string first
    property string second
    property string note
    property var lines: []
    signal closed()

    function open(a, b) {
        first = a; second = b
        const r = backend.diffFiles(a, b)
        note = r.note; lines = r.lines
        visible = true
        list.positionViewAtBeginning()
        list.forceActiveFocus()
    }
    function close() { visible = false; lines = []; closed() }

    Keys.onEscapePressed: close()

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    Rectangle {
        anchors.centerIn: parent
        width: parent.width - 60
        height: parent.height - 40
        radius: Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            anchors { fill: parent; margins: 16 }
            spacing: 8
            Text { Layout.fillWidth: true; text: "−  " + root.first; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.magenta; font.family: Theme.mono; font.pixelSize: 11 }
            Text { Layout.fillWidth: true; text: "+  " + root.second; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.green; font.family: Theme.mono; font.pixelSize: 11 }
            Text { Layout.fillWidth: true; text: root.note; wrapMode: Text.Wrap; color: Theme.text; font.pixelSize: 13 }
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.lines
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                Keys.onUpPressed: flick(0, 900)
                Keys.onDownPressed: flick(0, -900)
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    width: list.width - 12; height: text.implicitHeight + 2
                    color: modelData.kind === "add" ? Theme.tint(Theme.green, 0.14) : modelData.kind === "del" ? Theme.tint(Theme.magenta, 0.14) : "transparent"
                    Text {
                        id: text
                        width: parent.width
                        text: row.modelData.text
                        textFormat: Text.PlainText
                        wrapMode: Text.WrapAnywhere
                        color: row.modelData.kind === "head" ? Theme.cyan : Theme.text
                        font.family: Theme.mono; font.pixelSize: 12
                    }
                }
            }
            NButton { Layout.alignment: Qt.AlignRight; hint: "Esc"; label: "Bezár"; accent: Theme.magenta; onClicked: root.close() }
        }
    }
}
