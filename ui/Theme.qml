pragma Singleton
import QtQuick

QtObject {
    property bool classic: false   // Total Commander-szerű világos nézet
    readonly property color bg: classic ? "#d4d0c8" : "#090b12"
    readonly property color surface: classic ? "#ffffff" : "#10131f"
    readonly property color raised: classic ? "#ece9e2" : "#171b2b"
    readonly property color line: classic ? "#9a968d" : "#242a40"
    readonly property color text: classic ? "#000000" : "#d9e2f5"
    readonly property color dim: classic ? "#45443f" : "#7783a3"
    readonly property color cyan: classic ? "#0a246a" : "#38e1ff"
    readonly property color magenta: classic ? "#c00000" : "#ff4fc3"
    readonly property color yellow: classic ? "#8a6100" : "#ffcf6b"
    readonly property color green: classic ? "#006b2d" : "#7dffa8"
    readonly property color violet: classic ? "#5b2a86" : "#a78bfa"
    readonly property string mono: "monospace"

    function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function kindColor(k) {
        return { dir: cyan, up: dim, image: magenta, video: violet, audio: green,
                 text: text, archive: yellow }[k] || dim
    }
}
