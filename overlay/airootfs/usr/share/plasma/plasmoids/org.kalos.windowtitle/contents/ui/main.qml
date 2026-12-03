// Shows the app you're using in the top bar, and nothing on the bare desktop.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation

    property string appName: ""
    property var appIcon: ""

    TaskManager.TasksModel {
        id: tasks
        groupMode: TaskManager.TasksModel.GroupDisabled
        onActiveTaskChanged: root.update()
        onDataChanged: root.update()
        onCountChanged: root.update()
    }

    function update() {
        const index = tasks.activeTask
        if (!index || !index.valid) {
            appName = ""
            return
        }
        appName = tasks.data(index, TaskManager.AbstractTasksModel.AppName)
            || tasks.data(index, Qt.DisplayRole) || ""
        appIcon = tasks.data(index, Qt.DecorationRole)
        // The desktop's own dialogs (widget settings and the like) are just part of KalOS.
        if (appName === "Plasma" || appName === "plasmashell") {
            appName = "KalOS"
            appIcon = "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"
        }
    }
    Component.onCompleted: update()

    fullRepresentation: Item {
        Layout.minimumWidth: root.appName ? pill.width + 6 : 0
        Layout.maximumWidth: Layout.minimumWidth
        Rectangle {
            id: pill
            visible: root.appName !== ""
            anchors.verticalCenter: parent.verticalCenter
            width: row.implicitWidth + 22
            height: 26
            radius: 13
            color: "#16ffffff"
            RowLayout {
                id: row
                anchors.centerIn: parent
                spacing: 7
                Kirigami.Icon { source: root.appIcon; implicitWidth: 15; implicitHeight: 15 }
                PC3.Label {
                    text: root.appName
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    font.pointSize: 9
                    font.weight: Font.DemiBold
                    Layout.maximumWidth: 220
                }
            }
        }
    }
}
