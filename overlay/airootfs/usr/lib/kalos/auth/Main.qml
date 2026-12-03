// The password window: a dimmed screen with one card in the middle.
// Text from the requesting program is always shown as plain text.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: win
    title: "Authentication Required"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visibility: auth.active ? Window.FullScreen : Window.Hidden

    readonly property color ink: "#eceef8"
    readonly property color dim: "#9aa0b8"
    readonly property color accent: "#7c6cff"
    property bool details: false
    property bool reveal: false

    onVisibleChanged: if (visible) { requestActivate(); field.forceActiveFocus() }
    onClosing: close => { close.accepted = false; auth.cancel() }

    Connections {
        target: auth
        function onCleared() { field.clear(); win.reveal = false; if (!auth.active) win.details = false }
        function onChanged() { if (auth.active && !auth.busy) field.forceActiveFocus() }
    }

    Shortcut { sequence: "Escape"; onActivated: auth.cancel() }

    function send() {
        if (auth.busy) return
        const answer = field.text
        field.clear()
        auth.submit(answer)
    }

    component Action: AbstractButton {
        id: button
        property bool primary: false
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 42
        opacity: enabled ? 1 : 0.5
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 12
            color: button.primary ? (button.hovered ? "#8f81ff" : win.accent)
                                  : (button.hovered ? "#24ffffff" : "#16ffffff")
            border.width: button.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: Text {
            text: button.text; color: "white"; font.family: "Inter"; font.pixelSize: 14; font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
    }

    component Line: Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        color: win.dim
        font.family: "Inter"
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
    }

    Rectangle {
        anchors.fill: parent
        color: "#b3070912"
        MouseArea { anchors.fill: parent }  // clicks outside the card do nothing
    }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: 400
        height: column.implicitHeight + 56
        radius: 22
        color: "#fa1b1e2b"
        border.color: "#24ffffff"

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 28 }
            spacing: 14

            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 60; height: 60; radius: 30
                color: "#2e7c6cff"
                // a padlock
                Rectangle { x: 21; y: 14; width: 18; height: 22; radius: 9; color: "transparent"; border.width: 3; border.color: "#a99dff" }
                Rectangle { x: 17; y: 27; width: 26; height: 19; radius: 5; color: "#a99dff" }
                Rectangle { x: 28; y: 33; width: 4; height: 7; radius: 2; color: "#2a2550" }
            }

            Line { text: "Authentication required"; color: win.ink; font.pixelSize: 19; font.weight: Font.DemiBold }
            Line { text: auth.message; maximumLineCount: 4; elide: Text.ElideRight }
            Line { text: auth.userName; color: win.ink; font.weight: Font.DemiBold; Layout.topMargin: 4 }

            TextField {
                id: field
                visible: !auth.confirm
                Layout.fillWidth: true
                implicitHeight: 44
                leftPadding: 14
                rightPadding: 62
                enabled: !auth.busy
                echoMode: auth.secret && !win.reveal ? TextInput.Password : TextInput.Normal
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                placeholderText: auth.busy ? "Checking…" : auth.prompt
                placeholderTextColor: win.dim
                color: win.ink
                font.family: "Inter"
                font.pixelSize: 14
                verticalAlignment: TextInput.AlignVCenter
                onAccepted: win.send()
                background: Rectangle {
                    radius: 12
                    color: "#14ffffff"
                    border.width: field.activeFocus ? 2 : 1
                    border.color: auth.error !== "" ? "#e5484d" : field.activeFocus ? win.accent : "#24ffffff"
                }
                AbstractButton {
                    anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    visible: auth.secret
                    width: 48; height: 28
                    onClicked: win.reveal = !win.reveal
                    contentItem: Text {
                        text: win.reveal ? "Hide" : "Show"; color: win.dim; font.family: "Inter"; font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle { radius: 8; color: parent.hovered ? "#1affffff" : "transparent" }
                }
            }

            Line { text: auth.error; visible: text !== ""; color: "#ff8a8e" }

            RowLayout {
                spacing: 10
                Action { text: "Cancel"; onClicked: auth.cancel() }
                Action { text: auth.confirm ? "Allow" : "Authenticate"; primary: true; enabled: !auth.busy; onClicked: win.send() }
            }

            AbstractButton {
                Layout.alignment: Qt.AlignHCenter
                onClicked: win.details = !win.details
                contentItem: Text {
                    text: win.details ? "Hide details" : "Show details"
                    color: parent.hovered || parent.visualFocus ? win.ink : win.dim
                    font.family: "Inter"; font.pixelSize: 12
                }
            }

            Line { visible: win.details; text: "Action: " + auth.actionId; font.pixelSize: 11; wrapMode: Text.WrapAnywhere }
        }
    }
}
