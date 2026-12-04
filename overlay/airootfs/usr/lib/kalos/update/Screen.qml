// Shown instead of the desktop while an update installs. "updater" is screen.py.
// Drawn in software, so it moves only small things.
import QtQuick
import QtQuick.Window
import "../common"

Window {
    id: win
    visible: true
    visibility: Window.FullScreen
    color: "#0b1020"
    title: "Updating KalOS"

    // nothing to click: no pointer
    MouseArea { anchors.fill: parent; cursorShape: Qt.BlankCursor }

    readonly property bool working: updater.state === "working"

    Column {
        anchors.centerIn: parent
        spacing: 22

        // dots chasing round a circle
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 64; height: 64
            visible: updater.state !== "failed"
            property int head: 0
            Timer { interval: 90; repeat: true; running: true; onTriggered: parent.head = (parent.head + 1) % 12 }
            Repeater {
                model: 12
                Rectangle {
                    required property int index
                    readonly property int behind: (parent.head - index + 12) % 12
                    width: 8; height: 8; radius: 4
                    x: 28 + 26 * Math.sin(index * Math.PI / 6)
                    y: 28 - 26 * Math.cos(index * Math.PI / 6)
                    color: behind < 4 ? "#2dd4bf" : "#8f7bff"
                    opacity: Math.max(0.12, 1 - behind / 8)
                }
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            color: "white"
            font { family: "Inter"; pixelSize: 30; weight: Font.DemiBold }
            text: updater.state === "failed" ? "The update did not finish"
                : updater.state === "restarting" ? "Restarting…"
                : "Updating KalOS to " + updater.version
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: text !== ""
            color: "#b3ffffff"
            font { family: "Inter"; pixelSize: 15 }
            text: updater.state === "failed" ? "KalOS will start as usual. Open Settings, Software Update, to see why and try again."
                : updater.detail
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: updater.state !== "failed"
            spacing: 14
            SmoothBar {
                id: bar
                anchors.verticalCenter: parent.verticalCenter
                width: 360
                implicitHeight: 6
                value: updater.percent
                active: win.working
                from: "#8f7bff"
                to: "#2dd4bf"
            }
            Text {
                width: 46
                color: "white"
                font { family: "Inter"; pixelSize: 15; weight: Font.DemiBold }
                text: Math.round(bar.shown) + "%"
            }
        }
    }
    Text {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 56 }
        visible: updater.state !== "failed"
        color: "#b3ffffff"
        font { family: "Inter"; pixelSize: 15 }
        text: "Do not turn off your computer. It may restart more than once."
    }
}
