import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

FocusScope {
    id: root
    property var model
    property bool active: false
    property color accent: Theme.cyan
    property alias current: list.currentIndex
    property int anchorRow: 0
    signal activated(var item)
    signal cursorMoved()
    signal dropped(var paths, string dest, bool move)

    function currentItem_() { return model.get(list.currentIndex) }
    function focusList() { list.forceActiveFocus() }
    function editPath() { pathField.text = model.path; pathField.visible = true; pathField.forceActiveFocus(); pathField.selectAll() }
    function go(path) { if (model.open(path)) focusList() }

    Connections {
        target: root.model
        function onReloaded(row) { list.currentIndex = row; root.anchorRow = row; list.positionViewAtIndex(row, ListView.Contain) }
        function onCursorNameRequested() { root.model.rememberCursor(root.currentItem_().name || "") }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 6

        // helyek
        Flow {
            Layout.fillWidth: true
            Layout.leftMargin: 5    // hely a dőlésnek
            spacing: 4
            Repeater {
                id: places
                model: backend.places()
                Item {
                    id: chip
                    required property var modelData
                    readonly property bool here: root.model.path === modelData.path
                    width: placeText.implicitWidth + 20; height: 24
                    Rectangle {
                        anchors.fill: parent
                        antialiasing: true
                        color: chip.here ? "#e8283c" : placeArea.containsMouse ? "#a81f30" : "#6e1622"
                        border.color: chip.here ? "#ff7480" : "#a8293a"
                        Behavior on color { ColorAnimation { duration: 120 } }
                        // jobbra döntött téglalap (a felirat egyenes marad)
                        transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -0.35, 0, 4.2,  0, 1, 0, 0,  0, 0, 1, 0,  0, 0, 0, 1) }
                    }
                    Text { id: placeText; anchors.centerIn: parent; text: chip.modelData.name; textFormat: Text.PlainText; color: "#ffffff"; font.pixelSize: 11; font.weight: chip.here ? Font.Bold : Font.Medium }
                    MouseArea { id: placeArea; anchors.fill: parent; hoverEnabled: true; onClicked: root.go(chip.modelData.path) }
                }
            }
            // csatlakoztatott meghajtók frissítése
            Timer { interval: 4000; running: true; repeat: true; onTriggered: { const p = backend.places(); if (JSON.stringify(p) !== JSON.stringify(places.model)) places.model = p } }
        }

        // útvonal
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 32
            radius: 8
            color: Theme.raised
            border.color: root.active ? Theme.tint(root.accent, 0.6) : Theme.line
            Text {
                visible: !pathField.visible
                anchors { fill: parent; leftMargin: 10; rightMargin: 10 }
                verticalAlignment: Text.AlignVCenter
                text: root.model.path
                elide: Text.ElideLeft
                color: root.active ? root.accent : Theme.dim
                font.family: Theme.mono; font.pixelSize: 12
            }
            MouseArea { anchors.fill: parent; onClicked: root.editPath() }
            TextField {
                id: pathField
                visible: false
                anchors.fill: parent
                leftPadding: 10
                color: Theme.text
                font.family: Theme.mono; font.pixelSize: 12
                background: null
                onAccepted: { if (root.model.open(text)) { visible = false; root.focusList() } }
                onActiveFocusChanged: if (!activeFocus) visible = false
                Keys.onEscapePressed: { visible = false; root.focusList() }
            }
        }

        // fejléc
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 38; Layout.rightMargin: 14
            spacing: 10
            Repeater {
                model: [ { k: "name", t: "Név", w: 0 }, { k: "ext", t: "Típus", w: 46 }, { k: "size", t: "Méret", w: 76 }, { k: "date", t: "Módosítva", w: 112 } ]
                Text {
                    required property var modelData
                    Layout.fillWidth: modelData.w === 0
                    Layout.preferredWidth: modelData.w || 50
                    visible: modelData.k !== "date" && modelData.k !== "ext" || root.width > 520
                    horizontalAlignment: modelData.k === "size" || modelData.k === "date" ? Text.AlignRight : Text.AlignLeft
                    text: modelData.t + (root.model.sortKey === modelData.k ? (root.model.sortDesc ? " ▾" : " ▴") : "")
                    color: root.model.sortKey === modelData.k ? root.accent : Theme.dim
                    font.pixelSize: 11
                    MouseArea { anchors.fill: parent; onClicked: { root.model.sortBy(modelData.k); root.focusList() } }
                }
            }
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: root.model
            clip: true
            focus: true
            currentIndex: 0
            boundsBehavior: Flickable.StopAtBounds
            interactive: false   // a húzás fájlt visz, nem görget
            highlightMoveDuration: 0
            readonly property int page: Math.max(1, Math.floor(height / 30) - 1)
            onCurrentIndexChanged: { positionViewAtIndex(currentIndex, ListView.Contain); root.cursorMoved() }

            ScrollBar.vertical: ScrollBar { id: bar; policy: ScrollBar.AsNeeded }
            WheelHandler {
                // Wayland alatt a görgő érintőpadként is érkezhet
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: (e) => list.contentY = Math.max(list.originY, Math.min(list.originY + Math.max(0, list.contentHeight - list.height), list.contentY - e.angleDelta.y * 0.75))
            }

            function move(to, mark) {
                to = Math.max(0, Math.min(count - 1, to))
                if (mark) root.model.markRange(currentIndex, to)
                currentIndex = to
                root.anchorRow = to
            }

            Keys.onPressed: (e) => {
                const shift = e.modifiers & Qt.ShiftModifier, ctrl = e.modifiers & Qt.ControlModifier
                e.accepted = true
                if (e.key === Qt.Key_Down) move(currentIndex + 1, shift)
                else if (e.key === Qt.Key_Up) move(currentIndex - 1, shift)
                else if (e.key === Qt.Key_PageDown) move(currentIndex + page, shift)
                else if (e.key === Qt.Key_PageUp) move(currentIndex - page, shift)
                else if (e.key === Qt.Key_Home) move(0, shift)
                else if (e.key === Qt.Key_End) move(count - 1, shift)
                else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                    const it = root.currentItem_()
                    if (ctrl && it.path) backend.openExternal(it.path); else if (it.path) root.activated(it)
                }
                else if (e.key === Qt.Key_Backspace) {
                    if (root.model.filter) root.model.setFilter(root.model.filter.slice(0, -1)); else root.model.up()
                }
                else if (e.key === Qt.Key_Insert || e.key === Qt.Key_Space) { root.model.toggleMark(currentIndex); move(currentIndex + 1, false) }
                else if (e.key === Qt.Key_A && ctrl) root.model.markAll(true)
                else if (e.key === Qt.Key_Escape) { if (root.model.filter) root.model.setFilter(""); else root.model.markAll(false) }
                else if (!ctrl && !(e.modifiers & Qt.AltModifier) && e.text.length === 1 && e.text > " " && e.text !== "\x7f") root.model.setFilter(root.model.filter + e.text)
                else e.accepted = false
            }

            delegate: Rectangle {
                id: row
                required property int index
                required property string name
                required property string path
                required property bool isDir
                required property string kind
                required property string ext
                required property string sizeText
                required property string dateText
                required property bool marked
                required property bool isLink
                readonly property bool cursor: ListView.isCurrentItem
                width: list.width
                height: 30
                radius: 6
                color: marked ? Theme.tint(Theme.magenta, cursor ? 0.28 : 0.16)
                     : cursor ? Theme.tint(root.accent, root.active ? 0.17 : 0.06)
                     : area.containsMouse || folderDrop.containsDrag ? Theme.raised : "transparent"
                border.color: folderDrop.containsDrag || cursor && root.active ? Theme.tint(root.accent, 0.75) : "transparent"

                Rectangle { visible: row.marked; width: 3; height: parent.height - 8; x: 2; anchors.verticalCenter: parent.verticalCenter; radius: 2; color: Theme.magenta }

                RowLayout {
                    anchors { fill: parent; leftMargin: 9; rightMargin: 14 }
                    spacing: 10
                    Item {
                        implicitWidth: 19; implicitHeight: 16
                        // mappa
                        Rectangle { visible: row.isDir && row.kind !== "up"; x: 1; y: 1; width: 8; height: 4; radius: 1; color: Theme.cyan }
                        Rectangle { visible: row.isDir && row.kind !== "up"; y: 3; width: 18; height: 12; radius: 3; color: Theme.tint(Theme.cyan, 0.28); border.color: Theme.cyan }
                        // fájl
                        Rectangle {
                            visible: !row.isDir
                            x: 2; width: 14; height: 16; radius: 3
                            color: Theme.tint(Theme.kindColor(row.kind), 0.16); border.color: Theme.kindColor(row.kind)
                            Text { anchors.centerIn: parent; text: ({ image: "▲", video: "▶", audio: "♪", text: "≡", archive: "▦" })[row.kind] || ""; color: Theme.kindColor(row.kind); font.pixelSize: 8 }
                        }
                        Text { visible: row.kind === "up"; anchors.centerIn: parent; text: "↰"; color: Theme.dim; font.pixelSize: 15 }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: row.name + (row.isLink ? "  ↗" : "")
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                        color: row.marked ? Theme.magenta : row.isDir ? Theme.text : Qt.darker(Theme.text, 1.08)
                        font.pixelSize: 13
                        font.weight: row.isDir ? Font.DemiBold : Font.Normal
                    }
                    Text { visible: root.width > 520; Layout.preferredWidth: 46; text: row.ext; textFormat: Text.PlainText; elide: Text.ElideRight; color: Theme.dim; font.pixelSize: 11 }
                    Text { Layout.preferredWidth: 76; horizontalAlignment: Text.AlignRight; text: row.sizeText; color: Theme.dim; font.family: Theme.mono; font.pixelSize: 11 }
                    Text { visible: root.width > 520; Layout.preferredWidth: 112; horizontalAlignment: Text.AlignRight; text: row.dateText; color: Theme.dim; font.family: Theme.mono; font.pixelSize: 11 }
                }

                DropArea {
                    id: folderDrop
                    anchors.fill: parent
                    enabled: row.isDir
                    onDropped: (d) => root.dropped(d.urls, row.path, d.proposedAction === Qt.MoveAction)
                }

                Item {
                    id: ghost
                    Drag.active: area.drag.active
                    Drag.dragType: Drag.Automatic
                    Drag.supportedActions: Qt.CopyAction | Qt.MoveAction
                    Drag.proposedAction: Qt.CopyAction
                }

                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    drag.target: row.name === ".." ? null : ghost
                    onPressed: (m) => {
                        root.focusList()
                        if (m.button === Qt.RightButton) { root.model.toggleMark(row.index) }
                        else if (m.modifiers & Qt.ControlModifier) root.model.toggleMark(row.index)
                        else if (m.modifiers & Qt.ShiftModifier) root.model.markRange(root.anchorRow, row.index)
                        if (!(m.modifiers & Qt.ShiftModifier)) root.anchorRow = row.index
                        list.currentIndex = row.index
                        if (row.name !== "..") {
                            const paths = row.marked ? root.model.selection(row.index) : [row.path]
                            ghost.Drag.mimeData = { "text/uri-list": paths.map(p => backend.url(p).toString()).join("\r\n") }
                        }
                    }
                    onDoubleClicked: (m) => { if (m.button === Qt.LeftButton && !m.modifiers) root.activated(root.currentItem_()) }
                }
            }
        }

        // állapotsor
        Text {
            Layout.fillWidth: true
            Layout.leftMargin: 8
            text: root.model.error ? "⚠ " + root.model.error : root.model.filter ? "Szűrő: " + root.model.filter + "  (Esc törli)" : root.model.summary
            textFormat: Text.PlainText
            color: root.model.error ? Theme.yellow : root.model.filter ? root.accent : Theme.dim
            elide: Text.ElideRight
            font.pixelSize: 11
        }
    }

    // üres területre ejtés: az aktuális mappába
    DropArea {
        anchors.fill: parent
        z: -1
        onDropped: (d) => root.dropped(d.urls, root.model.path, d.proposedAction === Qt.MoveAction)
    }
}
