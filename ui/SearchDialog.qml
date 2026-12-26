import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Fájlkeresés (Alt+F7).
FocusScope {
    id: root
    visible: false
    property bool hidden: false
    property string status: ""
    signal closed()
    signal picked(string folder, string name)

    function open(folder, showHidden) {
        hidden = showHidden
        startField.text = folder
        results.clear(); status = ""
        visible = true
        nameField.forceActiveFocus(); nameField.selectAll()
    }
    function close() { backend.stopSearch(); visible = false; closed() }
    function run() {
        results.clear()
        status = "Keresek…"
        const error = backend.search(startField.text, nameField.text, textField.text, hidden)
        if (error) status = error
        list.forceActiveFocus()
    }
    function pick(i) {
        if (i < 0 || i >= results.count) return
        const r = results.get(i), folder = r.folder, name = r.name
        close()
        picked(folder, name)
    }

    Keys.onEscapePressed: close()

    ListModel { id: results }
    Connections {
        target: backend
        function onSearchFound(batch) { for (const r of batch) results.append(r); if (list.currentIndex < 0) list.currentIndex = 0 }
        function onSearchDone(note) { root.status = note }
    }

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    component Field: TextField {
        Layout.fillWidth: true
        color: Theme.text
        font.family: Theme.mono; font.pixelSize: 12
        selectionColor: Theme.tint(Theme.magenta, 0.45)
        background: Rectangle { radius: Theme.classic ? 0 : 8; color: Theme.raised; border.color: parent.activeFocus ? Theme.cyan : Theme.line }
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
            Text { text: "Keresés"; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                Label { text: "Név" }
                Field { id: nameField; placeholderText: "pl. *.jpg;*.png vagy a név egy része"; placeholderTextColor: Theme.dim }
                Label { text: "Tartalmazza" }
                Field { id: textField; placeholderText: "szöveg a fájlban (nem kötelező)"; placeholderTextColor: Theme.dim }
                Label { text: "Itt" }
                Field { id: startField }
            }
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: results
                currentIndex: -1
                boundsBehavior: Flickable.StopAtBounds
                highlightMoveDuration: 0
                activeFocusOnTab: true
                ScrollBar.vertical: ScrollBar {}
                Keys.onReturnPressed: root.pick(currentIndex)
                Keys.onEnterPressed: root.pick(currentIndex)
                delegate: Rectangle {
                    id: row
                    required property int index
                    required property string name
                    required property string folder
                    required property bool isDir
                    width: list.width; height: 36
                    color: ListView.isCurrentItem ? Theme.tint(Theme.cyan, 0.17) : "transparent"
                    Column {
                        anchors { fill: parent; leftMargin: 8; rightMargin: 14; topMargin: 2 }
                        Text { width: parent.width; text: row.isDir ? "[" + row.name + "]" : row.name; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.text; font.pixelSize: 13 }
                        Text { width: parent.width; text: row.folder; textFormat: Text.PlainText; elide: Text.ElideLeft; color: Theme.dim; font.family: Theme.mono; font.pixelSize: 10 }
                    }
                    MouseArea { anchors.fill: parent; onClicked: { list.currentIndex = row.index; list.forceActiveFocus() } onDoubleClicked: root.pick(row.index) }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: root.status; textFormat: Text.PlainText; color: Theme.dim; font.pixelSize: 11; elide: Text.ElideRight }
                NButton { label: "Keresés"; primary: true; onClicked: root.run() }
                NButton { label: "Leállít"; onClicked: backend.stopSearch() }
                NButton { label: "Odaugrik"; enabled: list.currentIndex >= 0 && results.count > 0; onClicked: root.pick(list.currentIndex) }
                NButton { hint: "Esc"; label: "Bezár"; accent: Theme.magenta; onClicked: root.close() }
            }
        }
    }
}
