pragma Singleton
import QtQuick

QtObject {
    readonly property color bg: "#090b12"
    readonly property color surface: "#10131f"
    readonly property color raised: "#171b2b"
    readonly property color line: "#242a40"
    readonly property color text: "#d9e2f5"
    readonly property color dim: "#7783a3"
    readonly property color cyan: "#38e1ff"
    readonly property color magenta: "#ff4fc3"
    readonly property color yellow: "#ffcf6b"
    readonly property color green: "#7dffa8"
    readonly property color violet: "#a78bfa"
    readonly property string mono: "monospace"

    function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function kindColor(k) {
        return { dir: cyan, up: dim, image: magenta, video: violet, audio: green,
                 text: text, archive: yellow }[k] || dim
    }
}
