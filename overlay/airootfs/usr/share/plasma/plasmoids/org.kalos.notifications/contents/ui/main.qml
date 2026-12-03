// KalOS Notifications: the bell on the top bar.
// This widget replaces Plasma's own notifications applet (which is not loaded): it shows the
// popups (Toasts.qml) and lists the history. Plasma's library still receives them.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.notificationmanager as NotificationManager
import org.kde.plasma.components as PC3
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    readonly property color accent: "#7c6cff"
    property date now: new Date()
    readonly property int unread: history.unreadNotificationsCount
    readonly property bool quiet: {
        const until = settings.notificationsInhibitedUntil
        return until !== undefined && !isNaN(until.getTime()) && now < until
    }

    toolTipMainText: "Notifications"
    toolTipSubText: quiet ? "Do Not Disturb is on" : unread > 0 ? unread + " unread" : "Nothing new"

    NotificationManager.Settings { id: settings }
    NotificationManager.Notifications {
        id: history
        showExpired: true
        showDismissed: true
        showJobs: false
        sortMode: NotificationManager.Notifications.SortByDate
        groupMode: NotificationManager.Notifications.GroupDisabled
        urgencies: NotificationManager.Notifications.CriticalUrgency
                   | NotificationManager.Notifications.NormalUrgency
                   | NotificationManager.Notifications.LowUrgency
    }

    Toasts {
        quiet: root.quiet
        hold: root.expanded
        accent: root.accent
        area: Plasmoid.containment.screenGeometry
    }

    // Only what arrives from now on can be unread.
    Component.onCompleted: history.lastRead = undefined

    // Opening (or closing) the list counts as having read it.
    onExpandedChanged: { now = new Date(); history.lastRead = undefined }
    Timer { interval: 30000; repeat: true; running: true; onTriggered: root.now = new Date() }

    function setQuiet(on) {
        if (on) {
            const until = new Date()
            until.setFullYear(until.getFullYear() + 1)  // until switched off again
            settings.notificationsInhibitedUntil = until
        } else {
            settings.notificationsInhibitedUntil = undefined
            settings.revokeApplicationInhibitions()
        }
        settings.save()
        now = new Date()
    }

    function clearAll() {
        for (let row = history.count - 1; row >= 0; --row) history.close(history.index(row, 0))
        history.clear(NotificationManager.Notifications.ClearExpired)
    }

    function age(when) {
        const minutes = Math.floor((now - when) / 60000)
        if (isNaN(minutes) || minutes < 1) return "now"
        if (minutes < 60) return minutes + " min"
        if (minutes < 1440) return Math.floor(minutes / 60) + " h"
        return Qt.formatDate(when, "d MMM")
    }

    preferredRepresentation: compactRepresentation

    compactRepresentation: MouseArea {
        Layout.minimumWidth: 32
        Layout.preferredWidth: 32
        Accessible.name: "Notifications"
        Accessible.role: Accessible.Button
        activeFocusOnTab: true
        Keys.onReturnPressed: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        property bool wasOpen: false
        onPressed: wasOpen = root.expanded
        onClicked: root.expanded = !wasOpen

        Kirigami.Icon {
            id: bell
            anchors.centerIn: parent
            width: 20
            height: 20
            source: Qt.resolvedUrl("bell.svg")
            isMask: true
            color: Kirigami.Theme.textColor
            opacity: root.quiet ? 0.45 : 1
        }
        Rectangle {  // slash: Do Not Disturb
            visible: root.quiet
            anchors.centerIn: bell
            width: 2
            height: 23
            radius: 1
            rotation: 45
            color: Kirigami.Theme.textColor
        }
        Rectangle {  // unread badge
            visible: root.unread > 0 && !root.expanded
            x: bell.x + bell.width - width / 2 - 2
            y: bell.y - 4
            width: Math.max(14, count.implicitWidth + 6)
            height: 14
            radius: 7
            color: root.accent
            PC3.Label {
                id: count
                anchors.centerIn: parent
                text: root.unread > 9 ? "9+" : root.unread
                color: "white"
                font.pixelSize: 9
                font.weight: Font.Bold
            }
        }
    }

    component Chip: Rectangle {
        id: chip
        property string text
        property bool on: false
        signal activated()
        implicitWidth: label.implicitWidth + 22
        implicitHeight: 28
        radius: 14
        opacity: enabled ? 1 : 0.45
        color: on ? root.accent : Qt.rgba(1, 1, 1, area.containsMouse ? 0.16 : 0.08)
        activeFocusOnTab: true
        border.color: activeFocus ? "white" : "transparent"
        Keys.onSpacePressed: activated()
        Keys.onReturnPressed: activated()
        Accessible.role: Accessible.Button
        Accessible.name: text
        PC3.Label { id: label; anchors.centerIn: parent; text: chip.text; color: "white"; font.pointSize: 9 }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: chip.activated() }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: 380
        Layout.minimumWidth: 340
        Layout.preferredHeight: 440
        Layout.minimumHeight: 320

        ColumnLayout {
            anchors { fill: parent; margins: 8 }
            spacing: 10

            RowLayout {
                spacing: 8
                PC3.Label { text: "Notifications"; font.pointSize: 13; font.weight: Font.DemiBold; Layout.fillWidth: true; Layout.leftMargin: 4 }
                Chip { text: "Do Not Disturb"; on: root.quiet; onActivated: root.setQuiet(!root.quiet) }
                Chip { text: "Clear all"; enabled: list.count > 0; onActivated: root.clearAll() }
            }

            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 8
                boundsBehavior: Flickable.StopAtBounds
                model: history

                delegate: Rectangle {
                    id: card
                    required property int index
                    required property var model

                    width: ListView.view.width
                    height: content.implicitHeight + 22
                    radius: 14
                    color: Qt.rgba(1, 1, 1, press.containsMouse ? 0.12 : 0.07)

                    // Clicking does whatever the sending app offered for "open".
                    MouseArea {
                        id: press
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: if (card.model.hasDefaultAction) {
                            history.invokeDefaultAction(history.index(card.index, 0))
                            root.expanded = false
                        }
                    }

                    RowLayout {
                        id: content
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 11 }
                        spacing: 10
                        Kirigami.Icon {
                            Layout.alignment: Qt.AlignTop
                            implicitWidth: 28
                            implicitHeight: 28
                            source: card.model.applicationIconName || card.model.iconName || "preferences-desktop-notification-bell"
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            PC3.Label {
                                Layout.fillWidth: true
                                text: (card.model.applicationName || "System") + "  ·  " + root.age(card.model.created)
                                textFormat: Text.PlainText
                                font.pointSize: 8
                                opacity: 0.65
                                elide: Text.ElideRight
                            }
                            PC3.Label {
                                Layout.fillWidth: true
                                text: card.model.summary || ""
                                textFormat: Text.PlainText
                                font.weight: Font.DemiBold
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                            }
                            PC3.Label {
                                Layout.fillWidth: true
                                visible: text !== ""
                                text: card.model.body || ""  // already cleaned by the notification service
                                textFormat: Text.StyledText
                                wrapMode: Text.Wrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                                opacity: 0.85
                                font.pointSize: 9
                            }
                        }
                        PC3.ToolButton {
                            Layout.alignment: Qt.AlignTop
                            icon.name: "window-close-symbolic"
                            Accessible.name: "Dismiss"
                            implicitWidth: 26
                            implicitHeight: 26
                            onClicked: history.close(history.index(card.index, 0))
                        }
                    }
                }

                PC3.Label {
                    anchors.centerIn: parent
                    visible: list.count === 0
                    text: "No notifications"
                    opacity: 0.6
                }
            }
        }
    }
}
