import QtQuick
import "."

Rectangle {
    id: root
    property string label
    property string hint
    property color accent: Theme.cyan
    property bool primary: false
    signal clicked()

    implicitWidth: row.implicitWidth + 24
    implicitHeight: 30
    radius: Theme.classic ? 0 : 8
    opacity: enabled ? 1 : 0.4
    color: area.containsMouse || primary ? Theme.tint(accent, area.pressed ? 0.3 : 0.16) : Theme.raised
    border.color: area.containsMouse || primary || activeFocus ? accent : Theme.line
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on border.color { ColorAnimation { duration: 120 } }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        Text { visible: root.hint !== ""; text: root.hint; color: root.accent; font.family: Theme.mono; font.pixelSize: 11; anchors.verticalCenter: parent.verticalCenter }
        Text { text: root.label; color: Theme.text; font.pixelSize: 13 }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        onClicked: root.clicked()
    }
}
