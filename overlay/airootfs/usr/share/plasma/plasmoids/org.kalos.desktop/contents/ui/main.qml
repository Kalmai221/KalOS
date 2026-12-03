// The thin strip at the end of the taskbar: click to see the desktop, click again to come back.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    toolTipMainText: "Show desktop"

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: source => disconnectSource(source)
    }
    property int launches: 0
    function toggle() {
        launches += 1
        shell.connectSource("busctl --user call org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component invokeShortcut s 'Show Desktop' #" + launches)
    }

    fullRepresentation: MouseArea {
        Layout.minimumWidth: 14
        Layout.maximumWidth: 14
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: "Show desktop"
        Keys.onReturnPressed: root.toggle()
        onClicked: root.toggle()
        Rectangle {
            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
            width: 2
            height: parent.height * 0.5
            radius: 1
            color: parent.containsMouse || parent.activeFocus ? "white" : "#40ffffff"
        }
    }
}
