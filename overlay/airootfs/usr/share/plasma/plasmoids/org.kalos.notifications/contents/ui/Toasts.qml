// The popups that appear when a notification arrives, stacked in the top right corner.
// Text from the sending app is plain, except the body, which the service has already cleaned.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.notificationmanager as NotificationManager
import org.kde.plasma.core as PlasmaCore

PlasmaCore.Dialog {
    id: toasts

    property bool quiet: false     // Do Not Disturb: only critical ones appear
    property bool hold: false      // the bell's list is open, don't cover it
    property rect area             // geometry of the screen the bar is on
    property color accent: "#7c6cff"
    property int showing: 0        // cards currently visible

    type: PlasmaCore.Dialog.Notification
    location: PlasmaCore.Types.Floating
    flags: Qt.WindowDoesNotAcceptFocus
    backgroundHints: PlasmaCore.Dialog.NoBackground
    hideOnWindowDeactivate: false
    x: area.x + area.width - 360 - 12
    y: area.y + 56
    visible: showing > 0 && !hold

    // A property, not a child: a Dialog's only child is its content.
    property QtObject source: NotificationManager.Notifications {
        id: popups
        limit: 3
        showExpired: false
        showDismissed: false
        showJobs: false
        sortMode: NotificationManager.Notifications.SortByDate
        sortOrder: Qt.AscendingOrder  // newest at the bottom, so cards don't jump
        groupMode: NotificationManager.Notifications.GroupDisabled
        urgencies: NotificationManager.Notifications.CriticalUrgency
                   | NotificationManager.Notifications.NormalUrgency
                   | NotificationManager.Notifications.LowUrgency
    }

    mainItem: Item {
        width: 360
        height: Math.max(1, column.implicitHeight)

        Column {
            id: column
            width: parent.width
            spacing: 10

            Repeater {
                model: popups

                delegate: Rectangle {
                    id: card
                    required property int index
                    required property var model

                    readonly property bool critical: model.urgency === NotificationManager.Notifications.CriticalUrgency
                    readonly property bool shown: !toasts.quiet || critical
                    // 0 from the app means "stay until dismissed"; below 0 means "you decide"
                    readonly property int lifetime: critical || model.timeout === 0 ? 0 : model.timeout > 0 ? model.timeout : 6000
                    readonly property var actions: model.actionNames || []
                    property real remaining: 1

                    function row() { return popups.index(card.index, 0) }

                    width: column.width
                    height: shown ? content.implicitHeight + 28 : 0
                    visible: shown
                    radius: 18
                    color: "#f61b1e2b"
                    border.width: 1
                    border.color: critical ? "#e5484d" : "#2affffff"

                    onShownChanged: toasts.showing += shown ? 1 : -1
                    Component.onCompleted: { if (shown) toasts.showing += 1; arrive.start() }
                    Component.onDestruction: if (shown) toasts.showing -= 1

                    // Silenced ones go straight to the list behind the bell.
                    Timer { interval: 1; running: !card.shown; onTriggered: popups.expire(card.row()) }

                    NumberAnimation on remaining {
                        from: 1
                        to: 0
                        duration: Math.max(1, card.lifetime)
                        running: card.lifetime > 0 && card.shown
                        paused: running && (hover.hovered || toasts.hold)
                        onFinished: popups.expire(card.row())
                    }

                    transform: Translate { id: slide }
                    ParallelAnimation {
                        id: arrive
                        NumberAnimation { target: slide; property: "x"; from: 40; to: 0; duration: 220; easing.type: Easing.OutCubic }
                        NumberAnimation { target: card; property: "opacity"; from: 0; to: 1; duration: 220 }
                    }

                    HoverHandler { id: hover }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: card.model.hasDefaultAction ? popups.invokeDefaultAction(card.row()) : popups.expire(card.row())
                    }

                    RowLayout {
                        id: content
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                        spacing: 12

                        Rectangle {
                            Layout.alignment: Qt.AlignTop
                            implicitWidth: 44
                            implicitHeight: 44
                            radius: 13
                            color: card.critical ? "#33e5484d" : Qt.alpha(toasts.accent, 0.18)
                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 28
                                height: 28
                                source: card.model.applicationIconName || card.model.iconName || "preferences-desktop-notification-bell"
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            RowLayout {
                                spacing: 6
                                Text {
                                    Layout.fillWidth: true
                                    text: card.model.applicationName || "System"
                                    textFormat: Text.PlainText
                                    elide: Text.ElideRight
                                    color: "#9aa0b8"
                                    font.family: "Inter"
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                Rectangle {
                                    implicitWidth: 22
                                    implicitHeight: 22
                                    radius: 11
                                    color: closeArea.containsMouse ? "#e5484d" : "#14ffffff"
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Dismiss"
                                    Image { anchors.centerIn: parent; source: "file:///usr/share/aurorae/themes/KalOS/close.svg"; sourceClipRect: Qt.rect(0, 0, 28, 28); width: 22; height: 22 }
                                    MouseArea { id: closeArea; anchors.fill: parent; hoverEnabled: true; onClicked: popups.close(card.row()) }
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                visible: text !== ""
                                text: card.model.summary || ""
                                textFormat: Text.PlainText
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                color: "#eef0f8"
                                font.family: "Inter"
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                visible: text !== ""
                                text: card.model.body || ""
                                textFormat: Text.StyledText
                                wrapMode: Text.Wrap
                                maximumLineCount: 4
                                elide: Text.ElideRight
                                color: "#c4c8d8"
                                font.family: "Inter"
                                font.pixelSize: 12
                            }
                            Flow {
                                Layout.fillWidth: true
                                Layout.topMargin: 6
                                visible: card.actions.length > 0
                                spacing: 8
                                Repeater {
                                    model: card.actions
                                    delegate: Rectangle {
                                        id: action
                                        required property int index
                                        required property string modelData
                                        width: actionText.implicitWidth + 24
                                        height: 28
                                        radius: 10
                                        color: actionArea.containsMouse ? toasts.accent : "#18ffffff"
                                        Text {
                                            id: actionText
                                            anchors.centerIn: parent
                                            text: card.model.actionLabels[action.index] || ""
                                            textFormat: Text.PlainText
                                            color: "white"
                                            font.family: "Inter"
                                            font.pixelSize: 12
                                        }
                                        MouseArea {
                                            id: actionArea
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            onClicked: popups.invokeAction(card.row(), action.modelData)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {  // time left
                        visible: card.lifetime > 0
                        anchors { left: parent.left; bottom: parent.bottom; leftMargin: 18; bottomMargin: 6 }
                        width: (parent.width - 36) * card.remaining
                        height: 3
                        radius: 2
                        color: toasts.accent
                        opacity: 0.8
                    }
                }
            }
        }
    }
}
