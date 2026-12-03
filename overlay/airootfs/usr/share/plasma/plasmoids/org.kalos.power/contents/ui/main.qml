// Power menu: lock, sign out, restart, shut down. Plasma asks for confirmation where it usually does.
import QtQuick
import QtQuick.Layouts
import org.kde.coreaddons as CoreAddons
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.plasma.private.sessions

PlasmoidItem {
    id: root
    toolTipMainText: "Power"
    toolTipSubText: "Lock, sign out, restart, shut down"
    preferredRepresentation: compactRepresentation

    SessionManagement { id: session }

    function act(what) {
        expanded = false
        what()
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: 34
        Layout.preferredWidth: 34
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.name: "Power"
        Accessible.role: Accessible.Button
        Keys.onReturnPressed: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        property bool wasOpen: false
        onPressed: wasOpen = root.expanded
        onClicked: root.expanded = !wasOpen
        Rectangle {
            anchors.centerIn: parent
            width: 26
            height: 26
            radius: 13
            color: root.expanded || parent.containsMouse ? "#c9e5484d" : "#16ffffff"
            Kirigami.Icon {
                anchors.centerIn: parent
                width: 14
                height: 14
                source: "system-shutdown-symbolic"
                isMask: true
                color: "white"
            }
        }
    }

    CoreAddons.KUser { id: user }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source.indexOf("/proc/uptime") >= 0) {
                const minutes = Math.floor(parseFloat(data.stdout) / 60)
                if (minutes >= 0) root.upFor = minutes < 60 ? "On for " + minutes + " min"
                    : "On for " + Math.floor(minutes / 60) + " h " + (minutes % 60) + " min"
            }
        }
    }
    property string upFor: ""
    property int reads: 0
    onExpandedChanged: if (root.expanded) { reads += 1; shell.connectSource("cat /proc/uptime #" + reads) }

    component Tile: Rectangle {
        id: tile
        property string icon
        property string text
        property color tint: "#7c6cff"
        signal activated()
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 86
        radius: 16
        color: area.containsMouse || activeFocus ? Qt.alpha(tint, 0.30) : "#14ffffff"
        border.color: activeFocus ? "white" : area.containsMouse ? Qt.alpha(tint, 0.7) : "transparent"
        activeFocusOnTab: visible
        Accessible.role: Accessible.Button
        Accessible.name: text
        Keys.onReturnPressed: activated()
        Keys.onSpacePressed: activated()
        Behavior on color { ColorAnimation { duration: 110 } }
        Column {
            anchors.centerIn: parent
            spacing: 8
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 40
                height: 40
                radius: 20
                color: Qt.alpha(tile.tint, area.containsMouse ? 1 : 0.85)
                Kirigami.Icon { anchors.centerIn: parent; width: 19; height: 19; source: tile.icon; isMask: true; color: "white" }
            }
            PC3.Label { anchors.horizontalCenter: parent.horizontalCenter; text: tile.text; font.pointSize: 9 }
        }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: tile.activated() }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: 300
        Layout.minimumWidth: 290
        Layout.preferredHeight: column.implicitHeight + 24
        Layout.minimumHeight: column.implicitHeight + 24
        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
            spacing: 10

            RowLayout {
                Layout.bottomMargin: 4
                spacing: 12
                Rectangle {
                    width: 44
                    height: 44
                    radius: 22
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#9a8cff" }
                        GradientStop { position: 1; color: "#4f8ef7" }
                    }
                    PC3.Label {
                        anchors.centerIn: parent
                        text: (user.fullName || user.loginName).charAt(0).toUpperCase()
                        color: "white"
                        font.pointSize: 14
                        font.weight: Font.DemiBold
                    }
                }
                ColumnLayout {
                    spacing: 0
                    PC3.Label { text: user.fullName || user.loginName; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                    PC3.Label { text: root.upFor; opacity: 0.65; font.pointSize: 8 }
                }
            }

            RowLayout {
                spacing: 10
                Tile { icon: "system-lock-screen-symbolic"; text: "Lock"; tint: "#7c6cff"; onActivated: root.act(() => session.lock()) }
                Tile { icon: "system-suspend-symbolic"; text: "Sleep"; tint: "#0f9d8a"; visible: session.canSuspend; onActivated: root.act(() => session.suspend()) }
                Tile { icon: "system-log-out-symbolic"; text: "Sign out"; tint: "#3b82f6"; onActivated: root.act(() => session.requestLogout()) }
            }
            RowLayout {
                spacing: 10
                Tile { icon: "system-reboot-symbolic"; text: "Restart"; tint: "#d9822b"; onActivated: root.act(() => session.requestReboot()) }
                Tile { icon: "system-shutdown-symbolic"; text: "Shut down"; tint: "#e5484d"; onActivated: root.act(() => session.requestShutdown()) }
            }
        }
    }
}
