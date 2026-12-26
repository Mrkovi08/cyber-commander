import QtQuick
import QtQuick.Layouts
import "."

// Egy oldal: fájllista, vagy fölötte a néző.
FocusScope {
    id: root
    property var model
    property color accent: Theme.cyan
    property bool active: false
    property bool full: false
    property string view: ""          // "" = lista, image, video, audio, text, info
    property string viewPath: ""
    property string realPath: ""      // archívumban lévő fájlnál a kicsomagolt példány
    readonly property alias list: files
    readonly property alias editor: textView
    readonly property alias media: mediaView
    readonly property bool dirty: view === "text" && textView.dirty
    signal step(int dir)
    signal closeRequested()
    signal toggleFull()
    signal patternRequested(bool on)
    signal menuRequested(bool onItem)
    signal pasteRequested()

    function show(path, kind) {
        mediaView.path = ""
        viewPath = path
        const real = backend.realPath(path)
        realPath = real
        view = kind === "other" || kind === "archive" || real === "" ? "info" : kind
        if (view === "video" || view === "audio") mediaView.path = real
        if (view === "text") textView.load(real)
    }
    function close() { mediaView.path = ""; view = ""; viewPath = ""; realPath = ""; textView.dirty = false }
    function focusContent() {
        if (view === "") files.focusList()
        else if (view === "image") image.forceActiveFocus()
        else if (view === "video" || view === "audio") mediaView.forceActiveFocus()
        else if (view === "text") textView.forceActiveFocus()
        else info.forceActiveFocus()
    }

    Rectangle {
        anchors.fill: parent
        radius: root.full || Theme.classic ? 0 : 14
        color: Theme.surface
        border.color: root.active ? Theme.tint(root.accent, 0.7) : Theme.line
        Behavior on border.color { ColorAnimation { duration: 160 } }
        // finom neon fény felül
        Rectangle {
            anchors { top: parent.top; horizontalCenter: parent.horizontalCenter }
            width: parent.width * 0.6; height: 2; radius: 1
            opacity: root.active && !Theme.classic ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200 } }
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 0.5; color: root.accent }
                GradientStop { position: 1; color: "transparent" }
            }
        }
    }
    TapHandler { onPressedChanged: if (pressed) root.focusContent() }

    FileList {
        id: files
        anchors { fill: parent; margins: Theme.classic ? 2 : 10 }
        visible: root.view === ""
        model: root.model
        accent: root.accent
        active: root.active
        onPatternRequested: (on) => root.patternRequested(on)
        onMenuRequested: (onItem) => root.menuRequested(onItem)
        onPasteRequested: root.pasteRequested()
    }

    ColumnLayout {
        anchors { fill: parent; margins: 10 }
        visible: root.view !== ""
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: root.viewPath.split("/").pop() + (root.dirty ? "  ●" : "")
                textFormat: Text.PlainText
                elide: Text.ElideMiddle
                color: root.accent
                font.pixelSize: 13; font.weight: Font.DemiBold
            }
            NButton { label: "Külső app"; onClicked: backend.openExternal(root.realPath || root.viewPath) }
            NButton { hint: "Esc"; label: "Bezár"; accent: Theme.magenta; onClicked: root.closeRequested() }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ImageViewer { id: image; anchors.fill: parent; visible: root.view === "image"; path: root.view === "image" ? root.realPath : ""; onStep: (d) => root.step(d) }
            MediaView { id: mediaView; anchors.fill: parent; visible: root.view === "video" || root.view === "audio"; audioOnly: root.view === "audio"; onStep: (d) => root.step(d); onToggleFull: root.toggleFull() }
            TextEditor { id: textView; anchors.fill: parent; visible: root.view === "text" }
            FocusScope {
                id: info
                anchors.fill: parent
                visible: root.view === "info"
                Column {
                    anchors.centerIn: parent
                    spacing: 14
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Ehhez nincs beépített néző"; color: Theme.dim; font.pixelSize: 14 }
                    NButton { anchors.horizontalCenter: parent.horizontalCenter; label: "Megnyitás külső appal"; primary: true; onClicked: backend.openExternal(root.realPath || root.viewPath) }
                }
            }
        }
    }
}
