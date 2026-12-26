import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Virtuális gépek (Ctrl+G): lista és beállítás.
FocusScope {
    id: root
    visible: false
    property var list: []
    property bool editing: false
    property bool isNew: false
    property string status
    property string missing
    property string removing          // törlés megerősítéséhez
    property var values: ({})
    property string hereDir
    property string hereIso
    property var picker: null         // nyitott ISO-tallózó: {folder, entries}
    signal closed()
    signal openFolder(string path)

    function open(folder, iso) {
        hereDir = folder; hereIso = iso
        editing = false; status = ""; removing = ""; picker = null
        missing = machines.missing()
        list = machines.machines()
        visible = true
        forceActiveFocus()
    }
    function close() { visible = false; closed() }
    function reload() { list = machines.machines() }
    function edit(m) {
        isNew = !m
        values = m ? Object.assign({}, m) : machines.defaults()
        if (!m && hereIso) values.iso = hereIso
        nameField.text = values.name; ramField.text = values.ram; cpuField.text = values.cpus
        diskField.text = values.disk; isoField.text = values.iso; shareField.text = values.share; portField.text = values.port
        windows.checked = values.system === "windows"; net.checked = values.net
        uefi.checked = values.uefi; full.checked = values.fullscreen
        status = ""; editing = true; picker = null
        nameField.forceActiveFocus()
    }
    function save() {
        const e = machines.save({ name: nameField.text, system: windows.checked ? "windows" : "linux",
            ram: ramField.text, cpus: cpuField.text, disk: diskField.text, iso: isoField.text, share: shareField.text,
            port: portField.text, net: net.checked, uefi: uefi.checked, fullscreen: full.checked }, isNew)
        status = e
        if (!e) { editing = false; reload(); forceActiveFocus() }
    }
    function browse(folder) { picker = machines.browse(folder) }
    function pick(entry) {
        if (entry.dir) { browse(entry.path); return }
        isoField.text = entry.path
        picker = null
        isoField.forceActiveFocus()
    }
    function start(name) {
        status = machines.start(name)
        reload()
    }

    Keys.onEscapePressed: { if (picker) { picker = null; forceActiveFocus() } else if (editing) { editing = false; status = ""; forceActiveFocus() } else close() }
    Timer { interval: 2000; repeat: true; running: root.visible && !root.editing; onTriggered: root.reload() }

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    component Field: TextField {
        Layout.fillWidth: true
        color: Theme.text
        font.family: Theme.mono; font.pixelSize: 12
        selectionColor: Theme.tint(Theme.magenta, 0.45)
        background: Rectangle { radius: Theme.classic ? 0 : 8; color: Theme.raised; border.color: parent.activeFocus ? Theme.cyan : Theme.line }
        onAccepted: root.save()
    }
    component Label: Text { color: Theme.text; font.pixelSize: 12 }
    component Check: CheckBox {
        id: check
        palette.windowText: Theme.text
        font.pixelSize: 12
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(760, parent.width - 40)
        height: Math.min(640, parent.height - 30)
        radius: Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            anchors { fill: parent; margins: 16 }
            spacing: 9
            Text { text: !root.editing ? "Virtuális gépek" : root.isNew ? "Új gép" : "Beállítások: " + root.values.name; textFormat: Text.PlainText; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }

            // hiányzó csomagok
            ColumnLayout {
                Layout.fillWidth: true
                visible: root.missing !== "" && !root.editing
                Label { Layout.fillWidth: true; text: "Előbb ezeket kell feltenni (terminálban):"; color: Theme.yellow }
                RowLayout {
                    Layout.fillWidth: true
                    Field { id: command; readOnly: true; text: "sudo pacman -S --needed " + root.missing }
                    NButton { label: "Másol"; onClicked: backend.copyText(command.text) }
                    NButton { label: "Újra"; onClicked: root.missing = machines.missing() }
                }
            }

            // lista
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: !root.editing
                clip: true
                spacing: 4
                model: root.list
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                Label { anchors.centerIn: parent; visible: root.list.length === 0; text: "Még nincs gép. Az „Új gép” gombbal csinálhatsz egyet."; color: Theme.dim }
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    width: ListView.view.width - 8; height: 76
                    radius: Theme.classic ? 0 : 8
                    color: Theme.raised
                    border.color: modelData.running ? Theme.green : Theme.line
                    ColumnLayout {
                        anchors { fill: parent; margins: 8 }
                        spacing: 4
                        Label {
                            Layout.fillWidth: true
                            text: row.modelData.name + (row.modelData.running ? "  ● fut" : "") + "   ·   " + row.modelData.ram + " MB · " + row.modelData.cpus + " mag · " + row.modelData.disk + " GB"
                            textFormat: Text.PlainText; elide: Text.ElideRight
                            color: row.modelData.running ? Theme.green : Theme.text; font.pixelSize: 13
                        }
                        RowLayout {
                            spacing: 6
                            NButton { visible: !row.modelData.running; label: "Indítás"; primary: true; enabled: root.missing === ""; onClicked: root.start(row.modelData.name) }
                            NButton { visible: row.modelData.running; label: "Leállítás"; onClicked: { root.status = machines.shutdown(row.modelData.name) || "Leállítási jelet küldtem a gépnek." } }
                            NButton { visible: row.modelData.running; label: "Kikapcsol erővel"; accent: Theme.magenta; onClicked: { machines.kill(row.modelData.name); root.status = "Kikapcsoltam." } }
                            NButton { label: "Közös mappa"; onClicked: { const p = row.modelData.share; root.close(); root.openFolder(p) } }
                            NButton { label: "Beállít"; enabled: !row.modelData.running; onClicked: root.edit(row.modelData) }
                            NButton {
                                label: root.removing === row.modelData.name ? "Biztos? Kukába" : "Töröl"
                                enabled: !row.modelData.running; accent: Theme.magenta
                                onClicked: {
                                    if (root.removing !== row.modelData.name) { root.removing = row.modelData.name; return }
                                    root.removing = ""; root.status = machines.remove(row.modelData.name); root.reload()
                                }
                            }
                        }
                    }
                }
            }

            // űrlap
            GridLayout {
                Layout.fillWidth: true
                visible: root.editing
                columns: 2
                columnSpacing: 10
                Label { text: "Név" }
                Field { id: nameField; readOnly: !root.isNew }
                Label { text: "Memória (MB)" }
                Field { id: ramField }
                Label { text: "Processzormag" }
                Field { id: cpuField }
                Label { text: "Lemez (GB)" }
                Field { id: diskField; readOnly: !root.isNew }
                Label { text: "Telepítő ISO" }
                RowLayout {
                    Field { id: isoField; placeholderText: "állj a panelen egy .iso fájlra, vagy írd be az útvonalát"; placeholderTextColor: Theme.dim }
                    NButton { visible: root.hereIso !== ""; label: "Kijelölt ISO"; onClicked: isoField.text = root.hereIso }
                    NButton { label: "Tallózás…"; onClicked: { root.browse(isoField.text || root.hereDir); root.forceActiveFocus() } }
                }
                Label { text: "Közös mappa" }
                RowLayout {
                    Field { id: shareField; placeholderText: "üresen: a gép saját „kozos” mappája"; placeholderTextColor: Theme.dim }
                    NButton { label: "Panel mappája"; onClicked: shareField.text = root.hereDir }
                }
                Label { text: "SSH-port" }
                Field { id: portField }
                Label { text: "Egyéb" }
                Flow {
                    Layout.fillWidth: true
                    Check { id: windows; text: "Windows lesz benne" }
                    Check { id: net; text: "Hálózat" }
                    Check { id: uefi; text: "UEFI"; enabled: root.isNew }
                    Check { id: full; text: "Teljes képernyőn" }
                }
            }
            Label {
                Layout.fillWidth: true
                visible: root.editing
                wrapMode: Text.Wrap; color: Theme.dim; font.pixelSize: 11
                text: "Linux gépben a közös mappa magától megjelenik a /mnt/kozos alatt (újabb, systemd-s rendszereken).\nHa mégsem:  sudo mount -t virtiofs commander /mnt\nSFTP-hez a gépben fusson az SSH-szerver, majd Ctrl+N:  sftp://felhasználó@127.0.0.1:<SSH-port>"
            }
            Item { Layout.fillHeight: true; visible: root.editing }

            Label { Layout.fillWidth: true; visible: root.status !== ""; text: root.status; textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: 7; color: Theme.yellow }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                NButton { visible: !root.editing; label: "Új gép"; onClicked: root.edit(null) }
                NButton { visible: root.editing; label: "Mentés"; primary: true; onClicked: root.save() }
                NButton { visible: root.editing; label: "Vissza"; onClicked: { root.editing = false; root.status = ""; root.forceActiveFocus() } }
                NButton { hint: "Esc"; label: "Bezár"; accent: Theme.magenta; onClicked: root.close() }
            }
        }

        // ISO tallózó az űrlap fölött
        Rectangle {
            anchors.fill: parent
            visible: root.picker !== null
            radius: parent.radius
            color: Theme.surface
            border.color: Theme.tint(Theme.cyan, 0.6)
            MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }
            ColumnLayout {
                anchors { fill: parent; margins: 16 }
                spacing: 9
                Text { text: "Telepítő ISO kiválasztása"; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold }
                Label { Layout.fillWidth: true; text: root.picker ? root.picker.folder : ""; textFormat: Text.PlainText; elide: Text.ElideLeft; color: Theme.dim; font.family: Theme.mono }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: root.picker ? root.picker.entries : []
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Rectangle {
                        id: entry
                        required property var modelData
                        width: ListView.view.width - 10; height: 28
                        radius: Theme.classic ? 0 : 6
                        color: area.containsMouse ? Theme.tint(Theme.cyan, 0.18) : "transparent"
                        Text {
                            anchors { fill: parent; leftMargin: 8; rightMargin: 8 }
                            verticalAlignment: Text.AlignVCenter
                            text: (entry.modelData.dir ? "📁  " : "💿  ") + entry.modelData.name
                            textFormat: Text.PlainText; elide: Text.ElideMiddle
                            color: entry.modelData.dir ? Theme.text : Theme.cyan; font.pixelSize: 13
                        }
                        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: root.pick(entry.modelData) }
                    }
                }
                Label { visible: root.picker !== null && !root.picker.entries.some(e => !e.dir); text: "Ebben a mappában nincs .iso fájl."; color: Theme.dim }
                NButton { Layout.alignment: Qt.AlignRight; hint: "Esc"; label: "Mégse"; accent: Theme.magenta; onClicked: { root.picker = null; root.forceActiveFocus() } }
            }
        }
    }
}
