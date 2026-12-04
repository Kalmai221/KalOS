// The KalOS progress bar. Programs report progress in jumps; this glides between them, and a soft
// light keeps travelling while work goes on, so a long silent step does not look stuck.
// Show Math.round(shown) beside it so the number moves with the bar.
import QtQuick

Rectangle {
    id: bar

    property real value: 0          // 0..100, as reported
    property bool active: true      // work is going on
    property int glide: 900         // milliseconds to reach a new value
    property color from: "#7c6cff"  // the fill, left to right
    property color to: from

    property real shown: 0          // what is drawn
    Component.onCompleted: shown = Qt.binding(() => Math.max(0, Math.min(100, value)))
    // keeps its speed when the target moves again part way
    Behavior on shown { SmoothedAnimation { velocity: -1; duration: bar.glide } }

    property real glow: 0
    NumberAnimation on glow {
        from: 0; to: 1; duration: 1600
        loops: Animation.Infinite
        running: bar.active && bar.visible
    }

    function mix(a, b, t) { return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, 1) }

    implicitHeight: 10
    radius: height / 2
    color: "#26ffffff"
    Accessible.role: Accessible.ProgressBar

    Rectangle {
        id: fill
        height: parent.height
        radius: height / 2
        width: bar.shown <= 0 ? 0 : Math.max(height, parent.width * bar.shown / 100)
        // the light is part of the fill's own colour, so it follows the rounded ends
        readonly property real at: 0.02 + 0.96 * bar.glow
        readonly property real strength: bar.active ? Math.sin(Math.PI * bar.glow) * 0.45 : 0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: bar.from }
            GradientStop { position: Math.max(0.01, fill.at - 0.22); color: bar.mix(bar.from, bar.to, Math.max(0.01, fill.at - 0.22)) }
            GradientStop { position: fill.at; color: bar.mix(bar.mix(bar.from, bar.to, fill.at), Qt.color("white"), fill.strength) }
            GradientStop { position: Math.min(0.99, fill.at + 0.22); color: bar.mix(bar.from, bar.to, Math.min(0.99, fill.at + 0.22)) }
            GradientStop { position: 1; color: bar.to }
        }
    }
}
