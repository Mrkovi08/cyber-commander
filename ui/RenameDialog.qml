import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Csoportos átnevezés (Ctrl+M), élő előnézettel.
FocusScope {
    id: root
    visible: false
    property var paths: []
    property var rows: []
    property int caseMode: 0
    readonly property int errors: rows.filter(r => r.error).length
    readonly property int changes: rows.filter(r => !r.error && r.new !== r.old).length
    signal closed()
    signal applied(string message)

    function options() {
        return { name: nameMask.text, ext: extMask.text, search: searchField.text, replace: replaceField.text,
                 start: startField.text, digits: digitsField.text, case: caseMode }
    }
    function preview() { if (visible) rows = backend.renamePlan(paths, options()) }
    function open(list) {
        paths = list
        nameMask.text = "[N]"; extMask.text = "[E]"; searchField.text = ""; replaceField.text = ""
        startField.text = "1"; digitsField.text = "1"; caseMode = 0
        visible = true
        preview()
        nameMask.forceActiveFocus(); nameMask.selectAll()
    }
    function close() { visible = false; rows = []; closed() }
    function run() {
        if (errors || !changes) return
        const message = backend.renameMany(paths, options())
        close()
        applied(message)
    }

    Keys.onEscapePressed: close()

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    component Field: TextField {
        Layout.fillWidth: true
        color: Theme.text
        font.family: Theme.mono; font.pixelSize: 12
        selectionColor: Theme.tint(Theme.magenta, 0.45)
        background: Rectangle { radius: Theme.classic ? 0 : 8; color: Theme.raised; border.color: parent.activeFocus ? Theme.cyan : Theme.line }
        onTextChanged: root.preview()
        onAccepted: root.run()
    }
    component Label: Text { color: Theme.text; font.pixelSize: 12 }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(820, parent.width - 40)
        height: Math.min(620, parent.height - 40)
        radius: Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            anchors { fill: parent; margins: 16 }
            spacing: 10
            Text { text: "Csoportos átnevezés"; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }
            GridLayout {
                Layout.fillWidth: true
                columns: 4
                Label { text: "Név" }
                Field { id: nameMask }
                Label { text: "Kiterjesztés" }
                Field { id: extMask }
                Label { text: "Keres" }
                Field { id: searchField }
                Label { text: "Csere erre" }
                Field { id: replaceField }
                Label { text: "Számláló" }
                Field { id: startField; validator: IntValidator { bottom: 0; top: 999999999 } }
                Label { text: "Számjegy" }
                Field { id: digitsField; validator: IntValidator { bottom: 1; top: 9 } }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: "[N] név · [E] kiterjesztés · [C] számláló · [D] dátum"; color: Theme.dim; font.pixelSize: 11; elide: Text.ElideRight }
                NButton {
                    label: ["Betűk: változatlan", "Betűk: kicsi", "Betűk: NAGY", "Betűk: Szó Eleji"][root.caseMode]
                    onClicked: { root.caseMode = (root.caseMode + 1) % 4; root.preview() }
                }
            }
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.rows
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                delegate: RowLayout {
                    id: row
                    required property var modelData
                    width: list.width - 12; height: 22
                    spacing: 8
                    Text { Layout.fillWidth: true; Layout.preferredWidth: 1; text: row.modelData.old; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.dim; font.pixelSize: 12 }
                    Text { text: "→"; color: Theme.dim }
                    Text {
                        Layout.fillWidth: true; Layout.preferredWidth: 1
                        text: row.modelData.new + (row.modelData.error ? "  ⚠ " + row.modelData.error : "")
                        textFormat: Text.PlainText; elide: Text.ElideMiddle; font.pixelSize: 12
                        color: row.modelData.error ? Theme.magenta : row.modelData.new !== row.modelData.old ? Theme.text : Theme.dim
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: root.changes + " átnevezés" + (root.errors ? " · " + root.errors + " hibás sor" : ""); color: root.errors ? Theme.magenta : Theme.dim; font.pixelSize: 11 }
                NButton { label: "Átnevezés"; primary: true; enabled: !root.errors && root.changes > 0; onClicked: root.run() }
                NButton { hint: "Esc"; label: "Mégse"; accent: Theme.magenta; onClicked: root.close() }
            }
        }
    }
}
