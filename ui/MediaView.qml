import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia
import "."

FocusScope {
    id: root
    property string path
    property bool audioOnly: false
    property bool full: false
    signal step(int dir)
    signal toggleFull()

    readonly property bool playing: player.playbackState === MediaPlayer.PlayingState
    readonly property alias position: player.position
    function stop() { player.stop(); player.source = "" }
    function toggle() { if (playing) player.pause(); else player.play() }
    function seek(ms) { player.position = Math.max(0, Math.min(player.duration, ms)) }
    function time(ms) {
        const s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60
        const two = (n) => (n < 10 ? "0" : "") + n
        return (h ? h + ":" + two(m) : m) + ":" + two(s % 60)
    }

    onPathChanged: { player.stop(); if (path) { player.source = backend.url(path); player.play() } else player.source = "" }

    Keys.onPressed: (e) => {
        e.accepted = true
        if (e.key === Qt.Key_Space) toggle()
        else if (e.key === Qt.Key_Right) seek(player.position + 5000)
        else if (e.key === Qt.Key_Left) seek(player.position - 5000)
        else if (e.key === Qt.Key_Up) volume.value = Math.min(1, volume.value + 0.05)
        else if (e.key === Qt.Key_Down) volume.value = Math.max(0, volume.value - 0.05)
        else if (e.key === Qt.Key_PageDown) step(1)
        else if (e.key === Qt.Key_PageUp) step(-1)
        else if (e.key === Qt.Key_F) toggleFull()
        else if (e.key === Qt.Key_M) audio.muted = !audio.muted
        else e.accepted = false
    }

    MediaPlayer {
        id: player
        videoOutput: video
        audioOutput: AudioOutput { id: audio; volume: volume.value }
    }

    Rectangle {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: controls.top; bottomMargin: 8 }
        radius: 10
        color: "#000000"
        VideoOutput { id: video; anchors.fill: parent }
        Text { anchors.centerIn: parent; visible: root.audioOnly; text: "♪"; color: root.playing ? Theme.magenta : Theme.dim; font.pixelSize: 96 }
        Text {
            anchors { fill: parent; margins: 20 }
            visible: player.error !== MediaPlayer.NoError
            text: "Nem sikerült lejátszani: " + player.errorString
            wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: Theme.yellow
        }
        MouseArea { anchors.fill: parent; onClicked: { root.forceActiveFocus(); root.toggle() } onDoubleClicked: { root.toggle(); root.toggleFull() } }
    }

    ColumnLayout {
        id: controls
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 6
        component Track: Slider {
            id: s
            focusPolicy: Qt.NoFocus
            implicitHeight: 20
            background: Rectangle {
                x: s.leftPadding; y: s.topPadding + s.availableHeight / 2 - 2; width: s.availableWidth; height: 4; radius: 2; color: Theme.line
                Rectangle { width: s.visualPosition * parent.width; height: 4; radius: 2; color: Theme.cyan }
            }
            handle: Rectangle { x: s.leftPadding + s.visualPosition * (s.availableWidth - width); y: s.topPadding + s.availableHeight / 2 - height / 2; width: 12; height: 12; radius: 6; color: Theme.text; border.color: Theme.cyan; border.width: 2 }
        }
        Track {
            Layout.fillWidth: true
            to: Math.max(1, player.duration)
            value: player.position
            onMoved: root.seek(value)
        }
        RowLayout {
            spacing: 6
            NButton { label: "⏮"; onClicked: root.step(-1) }
            NButton { label: root.playing ? "⏸" : "▶"; primary: true; onClicked: root.toggle() }
            NButton { label: "⏭"; onClicked: root.step(1) }
            Text { text: root.time(player.position) + " / " + root.time(player.duration); color: Theme.dim; font.family: Theme.mono; font.pixelSize: 11 }
            Item { Layout.fillWidth: true }
            NButton { label: audio.muted ? "🔇" : "🔊"; onClicked: audio.muted = !audio.muted }
            Track { id: volume; Layout.preferredWidth: 80; Layout.minimumWidth: 40; value: 0.8 }
            NButton { label: "⛶"; onClicked: root.toggleFull() }
        }
    }
}
