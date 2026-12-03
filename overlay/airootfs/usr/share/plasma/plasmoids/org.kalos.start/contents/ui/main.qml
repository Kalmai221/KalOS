// Left end of the top bar: Search, Overview (all windows) and, with more than one, the desktops.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    readonly property color accent: "#7c6cff"

    TaskManager.VirtualDesktopInfo { id: desktops }
    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: source => disconnectSource(source)
    }
    property int launches: 0
    function run(command) {  // fixed commands only; the comment makes the engine run one again
        launches += 1
        shell.connectSource(command + " #" + launches)
    }

    component Pill: Rectangle {
        id: pill
        property string icon
        property string text
        signal activated()
        implicitWidth: row.implicitWidth + 20
        implicitHeight: 26
        radius: 13
        color: area.containsMouse ? "#2effffff" : "#16ffffff"
        border.color: activeFocus ? "white" : "transparent"
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: pill.text || pill.icon
        Keys.onReturnPressed: activated()
        Keys.onSpacePressed: activated()
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 6
            Kirigami.Icon { source: pill.icon; width: 14; height: 14; isMask: true; color: Kirigami.Theme.textColor }
            PC3.Label { visible: pill.text !== ""; text: pill.text; font.pointSize: 9; anchors.verticalCenter: parent.verticalCenter }
        }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: pill.activated() }
    }

    fullRepresentation: RowLayout {
        Layout.minimumWidth: implicitWidth
        spacing: 6
        Pill {
            Layout.leftMargin: 4
            icon: "search-symbolic"
            text: "Search"
            onActivated: root.run("busctl --user call org.kde.krunner /App org.kde.krunner.App display")
        }
        Pill {
            icon: "view-grid-symbolic"
            Accessible.name: "Overview"
            onActivated: root.run("busctl --user call org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component invokeShortcut s Overview")
        }
        Rectangle {
            visible: desktops.numberOfDesktops > 1
            implicitWidth: dots.implicitWidth + 16
            implicitHeight: 26
            radius: 13
            color: "#16ffffff"
            Row {
                id: dots
                anchors.centerIn: parent
                spacing: 5
                Repeater {
                    model: desktops.desktopIds
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        readonly property bool current: desktops.currentDesktop === modelData
                        width: current ? 20 : 8
                        height: 8
                        radius: 4
                        color: current ? root.accent : "#66ffffff"
                        Accessible.role: Accessible.Button
                        Accessible.name: "Desktop " + (index + 1)
                        Behavior on width { NumberAnimation { duration: 140 } }
                        MouseArea { anchors.fill: parent; anchors.margins: -5; onClicked: desktops.requestActivate(parent.modelData) }
                    }
                }
            }
        }
    }
}
