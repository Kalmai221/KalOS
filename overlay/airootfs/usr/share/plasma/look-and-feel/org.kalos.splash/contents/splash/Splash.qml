// KalOS loading screen. Plasma raises "stage" from 1 to 6 while the session starts, and closes
// the screen the moment it says 6, before that can be drawn: so the bar is full at 5.
// It sits on the default wallpaper, so the desktop seems to arrive around the logo.
// Nothing large moves: it has to stay smooth on machines that draw without a graphics card.
import QtQuick
import QtQuick.Shapes
import "file:///usr/lib/kalos/common"

Rectangle {
    id: root
    property int stage: 0
    readonly property real u: Math.max(0.75, height / 900)  // one design pixel

    color: "#0b1020"

    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/kalos.svg"
        sourceSize: Qt.size(root.width, root.height)
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle { anchors.fill: parent; color: "#080b18"; opacity: 0.45 }

    Column {
        id: middle
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -30 * root.u
        spacing: 30 * root.u

        opacity: 0
        transform: Translate { id: rise; y: 18 * root.u }
        ParallelAnimation {
            running: true
            NumberAnimation { target: middle; property: "opacity"; to: 1; duration: 600; easing.type: Easing.OutCubic }
            NumberAnimation { target: rise; property: "y"; to: 0; duration: 700; easing.type: Easing.OutCubic }
        }

        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 184 * root.u
            height: width

            // the track the light runs on
            Rectangle {
                anchors.fill: parent
                anchors.margins: 2 * root.u
                radius: width / 2
                color: "transparent"
                border.width: Math.max(1, 2 * root.u)
                border.color: "#1affffff"
            }
            // a comet: brightest at its head, fading to nothing behind it
            Shape {
                id: comet
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                RotationAnimator on rotation { from: 0; to: 360; duration: 1800; loops: Animation.Infinite }
                ShapePath {
                    strokeColor: "transparent"
                    fillGradient: ConicalGradient {
                        centerX: comet.width / 2; centerY: comet.height / 2
                        angle: 0
                        GradientStop { position: 0.0; color: "#ff2dd4bf" }
                        GradientStop { position: 0.18; color: "#cc8f7bff" }
                        GradientStop { position: 0.45; color: "#008f7bff" }
                        GradientStop { position: 1.0; color: "#002dd4bf" }
                    }
                    // a filled ring, 3 px thick, centred on the track
                    PathAngleArc { centerX: comet.width / 2; centerY: comet.height / 2; radiusX: comet.width / 2 - 1.5 * root.u; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
                    PathAngleArc { centerX: comet.width / 2; centerY: comet.height / 2; radiusX: comet.width / 2 - 4.5 * root.u; radiusY: radiusX; startAngle: 360; sweepAngle: -360 }
                }
            }
            Image {
                anchors.centerIn: parent
                source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"
                width: 104 * root.u
                height: width
                sourceSize: Qt.size(width, height)
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "KalOS"
            color: "white"
            font.family: "Inter"
            font.pixelSize: 40 * root.u
            font.weight: Font.DemiBold
            font.letterSpacing: 1.5 * root.u
        }
    }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: parent.height * 0.12
        spacing: 14 * root.u

        SmoothBar {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 300 * root.u
            implicitHeight: 6 * root.u
            value: Math.max(8, Math.min(100, root.stage * 20))
            glide: 1200
            from: "#8f7bff"
            to: "#2dd4bf"
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.stage < 3 ? "Starting your session" : root.stage < 5 ? "Loading your desktop" : "Almost ready"
            color: "#b3ffffff"
            font.family: "Inter"
            font.pixelSize: 14 * root.u
        }
    }
}
