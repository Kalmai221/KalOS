// KalOS window title bar: one surface with the app below it, a logo-coloured line along the top of
// the focused window (it flows unless turned off in KalOS Settings > Appearance), round buttons.
import QtQuick
import org.kde.kwin.decoration

Decoration {
    id: root

    // PAD and R in scripts/make-decoration.py must match, for the shadow
    readonly property int pad: 24
    readonly property int corner: 12
    readonly property int bar: 44

    readonly property bool maximized: decoration.client.maximized
    readonly property bool focused: decoration.client.active
    readonly property color violet: "#8f7bff"
    readonly property color teal: "#2dd4bf"

    property bool animate: true
    readonly property bool flowing: animate && focused && !maximized
    property real phase: 0

    // redraws only the focused window, 20 times a second: kind to machines without a graphics card
    Timer { interval: 50; repeat: true; running: root.flowing; onTriggered: root.phase = (root.phase + 0.01) % 1 }

    // the line's colour at p (0 left, 1 right): still, violet to teal; flowing, a loop of the two
    function shade(p, shift, moving) {
        const t = moving ? 0.5 - 0.5 * Math.cos(2 * Math.PI * (p - shift)) : p
        return Qt.rgba(violet.r + (teal.r - violet.r) * t, violet.g + (teal.g - violet.g) * t,
                       violet.b + (teal.b - violet.b) * t, 1)
    }

    function readConfig() {
        animate = String(decoration.readConfig("AnimateGradient", true)) !== "false"
    }

    DecorationOptions { id: options; deco: decoration }

    BorderImage {
        anchors.fill: parent
        visible: !root.maximized
        opacity: root.focused ? 1 : 0.55
        source: "shadow.svg"
        border { left: root.pad + root.corner; right: root.pad + root.corner; top: root.pad + root.corner; bottom: root.pad + root.corner }
    }

    Item {
        anchors.fill: parent
        anchors.margins: root.maximized ? 0 : root.pad

        // The line is what shows of this strip above the surface: full along the top, thinning round
        // the corners. Only a strip, so see-through apps do not get the colours behind them.
        Rectangle {
            visible: !root.maximized
            width: parent.width
            height: root.corner + 2
            topLeftRadius: root.corner
            topRightRadius: root.corner
            color: "#2affffff"
            gradient: root.focused ? line : null
            Gradient {
                id: line
                orientation: Gradient.Horizontal
                GradientStop { position: 0.00; color: root.shade(0.00, root.phase, root.flowing) }
                GradientStop { position: 0.25; color: root.shade(0.25, root.phase, root.flowing) }
                GradientStop { position: 0.50; color: root.shade(0.50, root.phase, root.flowing) }
                GradientStop { position: 0.75; color: root.shade(0.75, root.phase, root.flowing) }
                GradientStop { position: 1.00; color: root.shade(1.00, root.phase, root.flowing) }
            }
        }

        Rectangle {  // the surface: the background colour of KalOS apps
            anchors.fill: parent
            anchors.topMargin: root.maximized ? 0 : root.focused ? 2 : 1
            topLeftRadius: root.maximized ? 0 : root.corner
            topRightRadius: topLeftRadius
            color: root.focused ? "#15161f" : "#121319"
        }

        Item {
            id: titleRow
            width: parent.width
            height: root.bar

            ButtonGroup {
                id: leftButtons
                anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
                height: 28
                spacing: 8
                explicitSpacer: 10
                buttons: options.titleButtonsLeft
                menuButton: menuComponent
                minimizeButton: minimizeComponent
                maximizeButton: maximizeComponent
                closeButton: closeComponent
            }
            Text {
                anchors {
                    left: leftButtons.right; leftMargin: leftButtons.width > 0 ? 10 : 0
                    right: rightButtons.left; rightMargin: 10
                    verticalCenter: parent.verticalCenter
                }
                text: decoration.client.caption
                textFormat: Text.PlainText
                font: options.titleFont
                elide: Text.ElideRight
                color: root.focused ? "#eceef8" : "#6eeceef8"
            }
            ButtonGroup {
                id: rightButtons
                anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                height: 28
                spacing: 8
                explicitSpacer: 10
                buttons: options.titleButtonsRight
                menuButton: menuComponent
                minimizeButton: minimizeComponent
                maximizeButton: maximizeComponent
                closeButton: closeComponent
            }
            Component.onCompleted: decoration.installTitleItem(titleRow)
        }
    }

    Component { id: menuComponent; MenuButton { width: 22; height: 28 } }
    Component { id: minimizeComponent; KalosButton { buttonType: DecorationOptions.DecorationButtonMinimize; picture: "minimize" } }
    Component {
        id: maximizeComponent
        KalosButton { buttonType: DecorationOptions.DecorationButtonMaximizeRestore; picture: root.maximized ? "restore" : "maximize" }
    }
    Component { id: closeComponent; KalosButton { buttonType: DecorationOptions.DecorationButtonClose; picture: "close" } }

    Component.onCompleted: {
        borders.setAllBorders(0)
        borders.setTitle(bar)
        maximizedBorders.setAllBorders(0)
        maximizedBorders.setTitle(bar)
        extendedBorders.setAllBorders(6)  // room to grab an edge and resize
        padding.setAllBorders(pad)
        readConfig()
    }
    Connections {
        target: decoration
        function onConfigChanged() { root.readConfig() }
    }
}
