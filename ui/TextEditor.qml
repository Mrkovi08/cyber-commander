import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

FocusScope {
    id: root
    property string path
    property bool dirty: false
    property string eol: "\n"
    property string encoding: "utf-8"
    property bool readOnly: false
    property string problem: ""
    property string original: ""
    property bool loading: false

    function load(file) {
        loading = true
        const r = backend.readText(file)
        path = file
        problem = r.error
        eol = r.eol || "\n"
        encoding = r.encoding || "utf-8"
        readOnly = r.readonly === true
        area.text = r.error ? "" : r.text
        original = area.text
        if (!r.error) backend.highlight(area.textDocument, file)
        area.cursorPosition = 0
        flick.contentX = 0; flick.contentY = 0
        dirty = false
        loading = false
        find.visible = false
    }
    function save() {
        if (!dirty || readOnly || problem) return true
        const error = backend.saveText(path, area.text, eol, encoding)
        if (error) { status.flash("⚠ " + error); return false }
        original = area.text
        dirty = false
        status.flash("Elmentve ✓")
        return true
    }
    function openFind() { find.visible = true; needle.forceActiveFocus(); needle.selectAll() }
    function findNext(back) {
        const t = area.text.toLowerCase(), n = needle.text.toLowerCase()
        if (!n) return
        let i = back ? t.lastIndexOf(n, area.selectionStart - 1) : t.indexOf(n, area.selectionEnd)
        if (i < 0 || back && area.selectionStart === 0) i = back ? t.lastIndexOf(n) : t.indexOf(n)
        if (i < 0) { status.flash("Nincs találat"); return }
        area.select(i, i + n.length)
    }

    onActiveFocusChanged: if (activeFocus && !area.activeFocus && !needle.activeFocus) area.forceActiveFocus()

    ColumnLayout {
        anchors.fill: parent
        spacing: 6

        RowLayout {
            id: find
            visible: false
            Layout.fillWidth: true
            TextField {
                id: needle
                Layout.fillWidth: true
                placeholderText: "Keresés…"
                placeholderTextColor: Theme.dim
                color: Theme.text
                background: Rectangle { radius: 8; color: Theme.raised; border.color: Theme.cyan }
                onAccepted: root.findNext(false)
                Keys.onEscapePressed: { find.visible = false; area.forceActiveFocus() }
            }
            NButton { label: "▴"; onClicked: root.findNext(true) }
            NButton { label: "▾"; onClicked: root.findNext(false) }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 10
            color: Theme.bg
            border.color: area.activeFocus ? Theme.tint(Theme.cyan, 0.5) : Theme.line
            Flickable {
                id: flick
                anchors { fill: parent; margins: 2 }
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                visible: !root.problem
                TextArea.flickable: TextArea {
                    id: area
                    focus: true
                    readOnly: root.readOnly
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.NoWrap
                    selectByMouse: true
                    persistentSelection: true
                    color: Theme.text
                    selectionColor: Theme.tint(Theme.magenta, 0.45)
                    selectedTextColor: "#ffffff"
                    font.family: Theme.mono
                    font.pixelSize: 13
                    tabStopDistance: 32
                    padding: 10
                    background: null
                    onTextChanged: if (!root.loading) root.dirty = text !== root.original
                }
                ScrollBar.vertical: ScrollBar {}
                ScrollBar.horizontal: ScrollBar {}
            }
            Text { anchors.fill: parent; anchors.margins: 20; visible: root.problem !== ""; text: root.problem; textFormat: Text.PlainText; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; color: Theme.yellow }
        }

        RowLayout {
            Layout.fillWidth: true
            Text {
                id: status
                property string message
                function flash(m) { message = m; fade.restart() }
                Timer { id: fade; interval: 3000; onTriggered: status.message = "" }
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: message || (root.readOnly ? "Csak olvasható" : root.dirty ? "● Nincs mentve" : root.encoding.toUpperCase() + (root.eol === "\n" ? " · LF" : " · CRLF"))
                color: root.dirty ? Theme.magenta : Theme.dim
                font.pixelSize: 11
            }
            NButton { hint: "Ctrl+F"; label: "Keresés"; onClicked: root.openFind() }
            NButton { hint: "Ctrl+S"; label: "Mentés"; primary: root.dirty; enabled: root.dirty && !root.readOnly; onClicked: root.save() }
        }
    }
}
