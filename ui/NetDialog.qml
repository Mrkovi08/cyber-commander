import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Csatlakozás szerverhez (Ctrl+N).
FocusScope {
    id: root
    visible: false
    property var servers: []
    property string status
    property bool asking: false
    property bool secret: false
    property bool working: false
    signal closed()
    signal opened(string path)

    function open() {
        servers = network.servers()
        status = ""; asking = false; working = false
        visible = true
        address.forceActiveFocus(); address.selectAll()
    }
    function close() { network.cancel(); reply.text = ""; visible = false; closed() }
    function connectTo(uri) {
        if (!uri.trim()) return
        working = true; asking = false; status = "Csatlakozom…"
        network.connectTo(uri)
    }
    function send() {
        network.answer(reply.text)
        reply.text = ""; asking = false; status = "Csatlakozom…"
    }

    Keys.onEscapePressed: close()

    Connections {
        target: network
        function onPrompt(text, secret) { root.status = text; root.secret = secret; root.asking = true; reply.forceActiveFocus() }
        function onFailed(message) { root.working = false; root.asking = false; root.status = message }
        function onConnected(path) { if (root.visible) { root.close(); root.opened(path) } }
    }

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    component Field: TextField {
        Layout.fillWidth: true
        color: Theme.text
        font.family: Theme.mono; font.pixelSize: 12
        background: Rectangle { radius: Theme.classic ? 0 : 8; color: Theme.raised; border.color: parent.activeFocus ? Theme.cyan : Theme.line }
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 40)
        height: column.implicitHeight + 36
        radius: Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
            spacing: 10
            Text { text: "Csatlakozás szerverhez"; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }
            Field { id: address; placeholderText: "sftp://felhasználó@gép/mappa (ftp://, dav:// is jó)"; placeholderTextColor: Theme.dim; onAccepted: root.connectTo(text) }
            Repeater {
                model: root.servers
                RowLayout {
                    id: saved
                    required property string modelData
                    Layout.fillWidth: true
                    NButton { Layout.fillWidth: true; label: saved.modelData; onClicked: { address.text = saved.modelData; root.connectTo(saved.modelData) } }
                    NButton { label: "Leválaszt"; onClicked: network.disconnectFrom(saved.modelData) }
                    NButton { label: "✕"; accent: Theme.magenta; onClicked: { network.forget(saved.modelData); root.servers = network.servers() } }
                }
            }
            Text { Layout.fillWidth: true; visible: root.status !== ""; text: root.status; textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: 10; color: Theme.text; font.pixelSize: 12 }
            Field { id: reply; visible: root.asking; echoMode: root.secret ? TextInput.Password : TextInput.Normal; onAccepted: root.send() }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                NButton { label: root.asking ? "Küldés" : "Csatlakozás"; primary: true; onClicked: root.asking ? root.send() : root.connectTo(address.text) }
                NButton { hint: "Esc"; label: "Mégse"; accent: Theme.magenta; onClicked: root.close() }
            }
        }
    }
}
