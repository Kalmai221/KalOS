// KalOS Control Center. The system work is done by /usr/lib/kalos/control/ctl.py.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    Plasmoid.icon: "configure"
    toolTipMainText: "Control Center"
    toolTipSubText: "Sound, screen and network"

    property var info: ({})
    property int serial: 0
    readonly property color accent: "#7c6cff"

    // Arguments are fixed words and whole numbers only, never user text.
    function ctl(args) {
        serial += 1  // a unique comment makes the engine run the command again
        shell.connectSource("python /usr/lib/kalos/control/ctl.py " + args + " #" + serial)
    }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (data["exit code"] === 0 && data.stdout) {
                try { root.info = JSON.parse(data.stdout) } catch (error) { console.warn(error) }
            }
        }
    }

    onExpandedChanged: if (root.expanded) ctl("status")
    Timer { interval: 4000; repeat: true; running: root.expanded; onTriggered: root.ctl("status") }

    component Tile: Rectangle {
        id: tile
        property string title
        property string detail
        property string symbol
        property bool on: false
        property bool available: true
        signal activated()

        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 60
        radius: 16
        opacity: available ? 1 : 0.45
        color: on ? root.accent : Qt.rgba(1, 1, 1, area.containsMouse && available ? 0.14 : 0.08)
        activeFocusOnTab: available
        border.color: activeFocus ? "white" : "transparent"
        Keys.onSpacePressed: if (available) activated()
        Keys.onReturnPressed: if (available) activated()
        Behavior on color { ColorAnimation { duration: 120 } }

        RowLayout {
            anchors { fill: parent; leftMargin: 14; rightMargin: 10 }
            spacing: 10
            Kirigami.Icon { source: tile.symbol; implicitWidth: 20; implicitHeight: 20; color: "white"; isMask: true }
            ColumnLayout {
                spacing: 0
                Layout.fillWidth: true
                PC3.Label { text: tile.title; color: "white"; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                PC3.Label { text: tile.detail; color: "white"; opacity: 0.7; font.pointSize: 8; elide: Text.ElideRight; Layout.fillWidth: true }
            }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            enabled: tile.available
            onClicked: tile.activated()
        }
    }

    component Level: Rectangle {
        id: level
        property string title
        property string symbol
        property var value  // percent, or null if there is nothing to control
        property int lowest: 0
        property string command

        Layout.fillWidth: true
        implicitHeight: 70
        radius: 16
        color: Qt.rgba(1, 1, 1, 0.08)
        enabled: value !== undefined && value !== null

        ColumnLayout {
            anchors { fill: parent; margins: 12 }
            spacing: 4
            RowLayout {
                PC3.Label { text: level.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
                PC3.Label { text: level.enabled ? Math.round(slider.value) + "%" : "Not available"; opacity: 0.7 }
            }
            RowLayout {
                spacing: 10
                Kirigami.Icon { source: level.symbol; implicitWidth: 18; implicitHeight: 18; isMask: true; color: "white" }
                PC3.Slider {
                    id: slider
                    Layout.fillWidth: true
                    from: level.lowest
                    to: 100
                    stepSize: 1
                    onMoved: send.restart()
                }
            }
        }
        // Follow the system, except while the user is dragging.
        Binding { target: slider; property: "value"; value: level.value; when: level.enabled && !slider.pressed && !send.running; restoreMode: Binding.RestoreNone }
        Timer { id: send; interval: 150; onTriggered: root.ctl("set " + level.command + " " + Math.round(slider.value)) }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: 340
        Layout.minimumWidth: 320
        Layout.preferredHeight: column.implicitHeight + 16
        Layout.minimumHeight: column.implicitHeight + 16

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 8 }
            spacing: 10

            PC3.Label { text: "Control Center"; font.pointSize: 13; font.weight: Font.DemiBold; Layout.leftMargin: 4 }

            GridLayout {
                columns: 2
                columnSpacing: 10
                rowSpacing: 10

                Tile {
                    readonly property var net: root.info.wifi || ({ present: false, on: false })
                    title: "Wi-Fi"
                    symbol: "network-wireless-symbolic"
                    available: net.present
                    on: net.on
                    detail: !net.present ? "No adapter" : net.on ? "On" : "Off"
                    onActivated: root.ctl("toggle wifi")
                }
                Tile {
                    readonly property var blue: root.info.bluetooth || ({ present: false, on: false })
                    title: "Bluetooth"
                    symbol: "network-bluetooth-symbolic"
                    available: blue.present
                    on: blue.on
                    detail: !blue.present ? "No adapter" : blue.on ? "On" : "Off"
                    onActivated: root.ctl("toggle bluetooth")
                }
                Tile {
                    title: "Sound"
                    symbol: root.info.muted ? "audio-volume-muted-symbolic" : "audio-volume-high-symbolic"
                    available: root.info.volume !== undefined && root.info.volume !== null
                    on: available && !root.info.muted
                    detail: !available ? "No output" : on ? "On" : "Muted"
                    onActivated: root.ctl("toggle mute")
                }
                Tile {
                    title: "Microphone"
                    symbol: root.info.micMuted ? "microphone-sensitivity-muted-symbolic" : "audio-input-microphone-symbolic"
                    available: root.info.mic !== undefined && root.info.mic !== null
                    on: available && !root.info.micMuted
                    detail: !available ? "No input" : on ? "On" : "Muted"
                    onActivated: root.ctl("toggle mic")
                }
                Tile {
                    title: "Night Light"
                    symbol: "redshift-status-on"
                    on: root.info.night === true
                    detail: on ? "Warm colours" : "Off"
                    onActivated: root.ctl("toggle night")
                }
                Tile {
                    title: "Settings"
                    symbol: "configure"
                    detail: "All options"
                    onActivated: { shell.connectSource("python /usr/lib/kalos/settings/main.py"); root.expanded = false }
                }
            }

            Level { title: "Volume"; symbol: "audio-volume-high-symbolic"; value: root.info.volume; command: "volume" }
            Level { title: "Brightness"; symbol: "brightness-high-symbolic"; value: root.info.brightness; command: "brightness"; lowest: 5 }
        }
    }
}
