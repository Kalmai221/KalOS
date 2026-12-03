// KalOS loading screen. Plasma raises "stage" from 1 to 6 while the session starts.
import QtQuick

Rectangle {
    id: root
    property int stage: 0

    gradient: Gradient {
        GradientStop { position: 0; color: "#0b1020" }
        GradientStop { position: 1; color: "#1b1f45" }
    }

    Column {
        anchors.centerIn: parent
        spacing: 22

        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"
            sourceSize: Qt.size(112, 112)
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "KalOS"
            color: "white"
            font.family: "Inter"
            font.pixelSize: 34
            font.weight: Font.DemiBold
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 220
            height: 5
            radius: 3
            color: "#26ffffff"
            Rectangle {
                height: parent.height
                radius: 3
                color: "#7c6cff"
                width: parent.width * Math.max(0.08, Math.min(1, root.stage / 6))
                Behavior on width { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
            }
        }
    }
}
