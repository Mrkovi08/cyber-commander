import QtQuick
import QtQuick.Layouts
import "."

// Felső sáv: az app neve és élő rendszerinfó.
Rectangle {
    id: root
    readonly property var s: sysinfo.stats
    implicitHeight: 70
    radius: 14
    color: Theme.surface
    border.color: Theme.line
    clip: true

    component Stat: ColumnLayout {
        id: stat
        property string name
        property string value
        property real level: -1
        property color accent: Theme.cyan
        spacing: 3
        Layout.minimumWidth: 74
        Text { text: stat.name; color: Theme.dim; font.pixelSize: 10; font.letterSpacing: 1.5 }
        Text { text: stat.value; color: Theme.text; font.family: Theme.mono; font.pixelSize: 13 }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 3
            radius: 2
            opacity: stat.level < 0 ? 0 : 1
            color: Theme.line
            Rectangle {
                width: parent.width * Math.max(0, Math.min(1, stat.level)); height: 3; radius: 2
                color: stat.level > 0.85 ? "#ff3347" : stat.accent
                Behavior on width { NumberAnimation { duration: 400 } }
            }
        }
    }

    RowLayout {
        anchors { fill: parent; leftMargin: 22; rightMargin: 18 }
        spacing: 24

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

        Text {
            Layout.fillWidth: true
            text: sysinfo.system
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: Theme.dim
            font.family: Theme.mono
            font.pixelSize: 11
        }

        Stat { name: "CPU"; value: Math.round((root.s.cpu || 0) * 100) + "%"; level: root.s.cpu || 0 }
        Stat { visible: root.s.temp !== undefined; name: "HŐFOK"; value: (root.s.temp || 0) + " °C"; level: (root.s.temp || 0) / 100; accent: Theme.yellow }
        Stat { name: "MEMÓRIA"; value: root.s.ramText || "–"; level: root.s.ram || 0; accent: Theme.magenta }
        Stat { visible: root.width > 900; name: "RENDSZERLEMEZ"; value: root.s.diskText || "–"; level: root.s.disk || 0; accent: Theme.violet }
        Stat { visible: root.s.battery !== undefined && root.width > 1000; name: root.s.charging ? "TÖLTŐDIK" : "AKKU"; value: (root.s.battery || 0) + "%"; level: -1 }
        Stat { visible: root.width > 1100; name: "BEKAPCSOLVA"; value: root.s.uptime || "–" }
    }
}
