import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Mappák összehasonlítása és szinkronizálása (Shift+F2). Törölni sosem töröl.
FocusScope {
    id: root
    visible: false
    property string leftDir
    property string rightDir
    property bool hidden: false
    property bool content: false
    property bool running: false
    property string status
    property var rows: []
    property var actions: []      // soronként 1: →, -1: ←, 0: marad
    readonly property int chosen: actions.filter(a => a !== 0).length
    signal closed()
    signal syncRequested(var pairs)

    function open(l, r, showHidden) {
        leftDir = l; rightDir = r; hidden = showHidden
        visible = true
        forceActiveFocus()
        run()
    }
    function run() {
        rows = []; actions = []
        const error = backend.compareFolders(leftDir, rightDir, content, hidden)
        running = !error
        status = error || "Összehasonlítok…"
    }
    function close() { backend.stopCompare(); visible = false; rows = []; actions = []; closed() }
    function cycle(i) {
        const r = rows[i]
        if (r.fixed) return
        const options = !r.right ? [1, 0] : !r.left ? [-1, 0] : [1, -1, 0]
        const a = actions.slice()
        a[i] = options[(options.indexOf(a[i]) + 1) % options.length]
        actions = a
    }
    function run_sync() {
        const pairs = []
        for (let i = 0; i < rows.length; i++) {
            const l = leftDir.replace(/\/$/, "") + "/" + rows[i].rel, r = rightDir.replace(/\/$/, "") + "/" + rows[i].rel
            if (actions[i] === 1) pairs.push([l, r])
            else if (actions[i] === -1) pairs.push([r, l])
        }
        close()
        syncRequested(pairs)
    }

    Keys.onEscapePressed: close()

    Connections {
        target: backend
        function onCompareDone(result, note) {
            if (!root.visible) return
            root.running = false
            root.status = note
            root.actions = result.map(r => r.action)
            root.rows = result
        }
    }

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(1000, parent.width - 40)
        height: parent.height - 40
        radius: Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            anchors { fill: parent; margins: 16 }
            spacing: 8
            Text { text: "Mappák összehasonlítása"; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }
            Text { Layout.fillWidth: true; text: "Bal:  " + root.leftDir + "\nJobb: " + root.rightDir; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.dim; font.family: Theme.mono; font.pixelSize: 11 }
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.rows
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    readonly property int action: root.actions[index] || 0
                    width: list.width - 12; height: 36
                    color: area.containsMouse ? Theme.raised : "transparent"
                    RowLayout {
                        anchors { fill: parent; leftMargin: 6; rightMargin: 6 }
                        spacing: 10
                        Column {
                            Layout.fillWidth: true
                            Text { width: parent.width; text: row.modelData.rel; textFormat: Text.PlainText; elide: Text.ElideMiddle; color: Theme.text; font.pixelSize: 13 }
                            Text { width: parent.width; text: (row.modelData.left || "nincs") + "   |   " + (row.modelData.right || "nincs"); color: Theme.dim; font.family: Theme.mono; font.pixelSize: 10; elide: Text.ElideRight }
                        }
                        Text { text: row.modelData.state; color: Theme.dim; font.pixelSize: 11 }
                        Text { Layout.preferredWidth: 40; horizontalAlignment: Text.AlignHCenter; text: row.action === 1 ? "→" : row.action === -1 ? "←" : "·"; color: row.action === 1 ? Theme.cyan : row.action === -1 ? Theme.magenta : Theme.dim; font.pixelSize: 20 }
                    }
                    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: root.cycle(row.index) }
                }
            }
            Text { Layout.fillWidth: true; text: root.status + (root.rows.length ? "  ·  Kattints egy sorra az irány váltásához. A nyíl irányába felülír, törölni nem töröl." : ""); wrapMode: Text.Wrap; color: Theme.dim; font.pixelSize: 11 }
            RowLayout {
                Layout.fillWidth: true
                NButton { label: root.content ? "Tartalom szerint: igen" : "Tartalom szerint: nem"; onClicked: { root.content = !root.content; root.run() } }
                Item { Layout.fillWidth: true }
                NButton { label: "Szinkronizál (" + root.chosen + ")"; primary: true; enabled: !root.running && root.chosen > 0; onClicked: root.run_sync() }
                NButton { hint: "Esc"; label: "Bezár"; accent: Theme.magenta; onClicked: root.close() }
            }
        }
    }
}
