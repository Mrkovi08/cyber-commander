import QtQuick
import "."

FocusScope {
    id: root
    property string path
    property real zoom: 1
    property int turn: 0
    signal step(int dir)

    onPathChanged: reset()
    function reset() { zoom = 1; turn = 0; img.x = 0; img.y = 0 }
    function scaleBy(f) { zoom = Math.max(0.1, Math.min(16, zoom * f)); if (zoom <= 1) { img.x = 0; img.y = 0 } }

    Keys.onPressed: (e) => {
        e.accepted = true
        if (e.key === Qt.Key_Right || e.key === Qt.Key_Down || e.key === Qt.Key_Space) step(1)
        else if (e.key === Qt.Key_Left || e.key === Qt.Key_Up) step(-1)
        else if (e.key === Qt.Key_Plus) scaleBy(1.25)
        else if (e.key === Qt.Key_Minus) scaleBy(0.8)
        else if (e.key === Qt.Key_0) reset()
        else if (e.key === Qt.Key_R) turn = (turn + 90) % 360
        else e.accepted = false
    }

    Item {
        id: stage
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: bar.top; bottomMargin: 8 }
        clip: true
        AnimatedImage {
            id: img
            readonly property bool side: root.turn % 180 !== 0
            readonly property real nw: implicitWidth
            readonly property real nh: implicitHeight
            readonly property real fit: nw > 0 ? Math.min(1, (side ? stage.height : stage.width) / nw, (side ? stage.width : stage.height) / nh) : 1
            property real ox: 0
            source: root.path ? backend.url(root.path) : ""
            width: nw * fit; height: nh * fit
            transform: [
                Rotation { origin.x: img.width / 2; origin.y: img.height / 2; angle: root.turn },
                Scale { origin.x: img.width / 2; origin.y: img.height / 2; xScale: root.zoom; yScale: root.zoom },
                Translate { x: (stage.width - img.width) / 2; y: (stage.height - img.height) / 2 }
            ]
            autoTransform: true
            asynchronous: true
            cache: false
            smooth: true
            mipmap: true
        }
        Text { anchors.centerIn: parent; visible: img.status === Image.Error; text: "Ezt a képet nem tudom megjeleníteni"; color: Theme.yellow }
        MouseArea {
            anchors.fill: parent
            property point last
            onPressed: (m) => { last = Qt.point(m.x, m.y); root.forceActiveFocus() }
            onPositionChanged: (m) => { img.x += m.x - last.x; img.y += m.y - last.y; last = Qt.point(m.x, m.y) }
            onDoubleClicked: root.reset()
            onWheel: (w) => root.scaleBy(w.angleDelta.y > 0 ? 1.15 : 1 / 1.15)
        }
    }

    Row {
        id: bar
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        spacing: 6
        NButton { label: "‹"; onClicked: root.step(-1) }
        NButton { label: "−"; onClicked: root.scaleBy(0.8) }
        NButton { label: Math.round(root.zoom * img.fit * 100) + "%"; onClicked: root.reset() }
        NButton { label: "+"; onClicked: root.scaleBy(1.25) }
        NButton { label: "↻"; onClicked: root.turn = (root.turn + 90) % 360 }
        NButton { label: "›"; onClicked: root.step(1) }
    }
}
