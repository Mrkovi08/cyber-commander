import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Egyetlen közös párbeszédablak.
FocusScope {
    id: root
    visible: false
    property string title
    property string body
    property bool hasInput: false
    property var buttons: []      // [{label, accent, run(text)}]; az első az Enter
    property var onCancel: null
    property int focusButton: 0
    signal closed()

    function ask(o) {
        title = o.title; body = o.body || ""; hasInput = o.input !== undefined
        buttons = o.buttons; onCancel = o.cancel || null; focusButton = o.focus || 0
        input.text = o.input || ""
        visible = true
        if (hasInput) {
            input.forceActiveFocus()
            const dot = o.selectStem ? input.text.lastIndexOf(".") : -1
            if (dot > 0) input.select(0, dot); else input.selectAll()
        } else keys.forceActiveFocus()
    }
    function hide() { visible = false; closed() }
    function press(i) {
        const b = buttons[i], value = input.text
        hide()
        if (b && b.run) b.run(value)
    }
    function cancel() { const c = onCancel; hide(); if (c) c() }

    Keys.onEscapePressed: cancel()

    Rectangle { anchors.fill: parent; color: "#b0050610" }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 40)
        height: column.implicitHeight + 36
        radius: 14
        color: Theme.surface
        border.color: Theme.tint(Theme.cyan, 0.6)
        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
            spacing: 12
            Text { Layout.fillWidth: true; text: root.title; textFormat: Text.PlainText; color: Theme.cyan; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.Wrap }
            Text { Layout.fillWidth: true; visible: root.body !== ""; text: root.body; textFormat: Text.PlainText; color: Theme.text; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 14; elide: Text.ElideRight }
            TextField {
                id: input
                Layout.fillWidth: true
                visible: root.hasInput
                color: Theme.text
                selectionColor: Theme.tint(Theme.magenta, 0.45)
                font.family: Theme.mono
                background: Rectangle { radius: 8; color: Theme.raised; border.color: Theme.line }
                onAccepted: root.press(0)
            }
            Flow {
                Layout.fillWidth: true
                layoutDirection: Qt.RightToLeft
                spacing: 8
                Repeater {
                    model: root.buttons
                    NButton {
                        required property var modelData
                        required property int index
                        label: modelData.label
                        accent: modelData.accent || Theme.cyan
                        primary: index === root.focusButton
                        onClicked: root.press(index)
                    }
                }
            }
        }
    }
    Item {
        id: keys
        Keys.onReturnPressed: root.press(root.focusButton)
        Keys.onEnterPressed: root.press(root.focusButton)
        Keys.onTabPressed: root.focusButton = (root.focusButton + 1) % root.buttons.length
        Keys.onLeftPressed: root.focusButton = (root.focusButton + 1) % root.buttons.length
        Keys.onRightPressed: root.focusButton = (root.focusButton + root.buttons.length - 1) % root.buttons.length
    }
}
