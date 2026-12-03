// KalOS lock screen. It takes the place of Plasma's LockScreenUi.qml (see tmpfiles.d/kalos-lockscreen.conf);
// LockScreen.qml around it, and kscreenlocker itself, stay stock.
//
// Rule: Qt.quit() unlocks. It is only ever called after the authenticator has succeeded.
import QtQuick
import org.kde.plasma.private.keyboardindicator as KeyboardIndicator
import org.kde.plasma.private.sessions

Item {
    id: ui

    readonly property color accent: "#7c6cff"
    readonly property color glass: "#b8151723"
    readonly property color line: "#26ffffff"
    readonly property color muted: "#a9adc4"
    property date now: new Date()
    property bool open: false        // the sign-in card, or just the clock
    property bool noPassword: false  // PAM accepted the account without asking for anything
    property bool busy: false
    property string pending: ""

    function wake() {
        if (!open) {
            open = true
            authenticator.startAuthenticating()
        }
        idle.restart()
        if (noPassword) unlock.forceActiveFocus()
        else password.forceActiveFocus()
    }

    function submit() {
        if (noPassword) {
            Qt.quit()
            return
        }
        if (busy) return
        busy = true
        root.notification = ""
        if (authenticator.pamTimeout) pending = password.text
        else authenticator.respond(password.text)
    }

    Connections {
        target: authenticator
        function onSucceeded() {
            authenticator.stopAuthenticating()
            if (authenticator.hadPrompt) {
                Qt.quit()
            } else {
                // no password on this account: ask for one deliberate click
                ui.noPassword = true
                ui.busy = false
                if (ui.open) unlock.forceActiveFocus()
            }
        }
        function onFailed(kind) {
            if (kind !== 0) return
            ui.busy = false
            password.text = ""
            root.notification = "That password did not work."
            shake.restart()
            authenticator.startAuthenticating()
        }
        function onInfoMessageChanged() { if (authenticator.infoMessage) root.notification = authenticator.infoMessage }
        function onErrorMessageChanged() { if (authenticator.errorMessage) root.notification = authenticator.errorMessage }
        function onPromptForSecretChanged() { if (ui.open) password.forceActiveFocus() }
        function onPamTimeoutChanged() {
            if (!authenticator.pamTimeout && ui.pending) {
                authenticator.respond(ui.pending)
                ui.pending = ""
            }
        }
    }

    Connections {
        target: root
        function onClearPassword() { password.text = ""; ui.busy = false }
    }

    SessionManagement { id: session }
    Connections {
        target: session
        function onAboutToSuspend() { password.text = "" }
    }
    KeyboardIndicator.KeyState { id: capsLock; key: Qt.Key_CapsLock }

    Timer { interval: 1000; repeat: true; running: true; onTriggered: ui.now = new Date() }
    Timer {
        id: idle
        interval: 30000
        onTriggered: if (!password.text) ui.open = false
    }

    focus: true
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape) {
            password.text = ""
            ui.open = false
            ui.forceActiveFocus()
        } else {
            const wasOpen = ui.open
            ui.wake()
            // the key that woke the screen is not lost
            if (!wasOpen && !ui.noPassword && event.text.length === 1 && event.text >= " ") password.text = event.text
        }
        event.accepted = true
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onClicked: ui.wake()
        onPositionChanged: if (ui.open) idle.restart()
    }

    Rectangle {
        anchors.fill: parent
        color: "#000000"
        opacity: ui.open ? 0.45 : 0.2
        Behavior on opacity { NumberAnimation { duration: 220 } }
    }

    component Label: Text {
        color: "white"
        font.family: "Inter"
        font.pixelSize: 14
    }

    component Pill: Rectangle {
        id: pill
        property string text
        signal activated()
        implicitWidth: caption.implicitWidth + 32
        implicitHeight: 38
        width: implicitWidth
        height: implicitHeight
        radius: 19
        color: area.containsMouse ? "#d0262940" : ui.glass
        border.color: activeFocus ? "white" : ui.line
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: text
        Keys.onReturnPressed: activated()
        Keys.onEnterPressed: activated()
        Keys.onSpacePressed: activated()
        Label { id: caption; anchors.centerIn: parent; text: pill.text; font.pixelSize: 13 }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: pill.activated() }
    }

    Row {
        anchors { left: parent.left; top: parent.top; margins: 24 }
        spacing: 10
        Image { source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"; sourceSize: Qt.size(30, 30) }
        Label { text: "KalOS"; font.pixelSize: 20; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
    }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        y: ui.open ? parent.height * 0.12 : parent.height * 0.3
        Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatDateTime(ui.now, "HH:mm")
            font.pixelSize: 96
            font.weight: Font.DemiBold
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatDateTime(ui.now, "dddd d MMMM")
            font.pixelSize: 19
            opacity: 0.85
        }
    }

    Label {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 90 }
        text: "Locked  ·  click or press any key"
        color: ui.muted
        opacity: ui.open ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }

    Rectangle {
        id: card
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * 0.42
        width: 360
        height: form.implicitHeight + 56
        radius: 24
        color: ui.glass
        border.color: ui.line
        opacity: ui.open ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        transform: Translate { id: nudge }

        SequentialAnimation {
            id: shake
            NumberAnimation { target: nudge; property: "x"; to: -10; duration: 50 }
            NumberAnimation { target: nudge; property: "x"; to: 10; duration: 80 }
            NumberAnimation { target: nudge; property: "x"; to: -6; duration: 70 }
            NumberAnimation { target: nudge; property: "x"; to: 0; duration: 60 }
        }

        MouseArea { anchors.fill: parent }  // clicks on the card stay on the card

        Column {
            id: form
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 28 }
            spacing: 14

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 84
                height: 84
                radius: 42
                gradient: Gradient {
                    GradientStop { position: 0; color: "#9a8cff" }
                    GradientStop { position: 1; color: "#4f8ef7" }
                }
                Label {
                    anchors.centerIn: parent
                    text: kscreenlocker_userName.charAt(0).toUpperCase()
                    font.pixelSize: 36
                    font.weight: Font.DemiBold
                }
            }

            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: kscreenlocker_userName
                font.pixelSize: 19
                font.weight: Font.DemiBold
            }

            Rectangle {
                visible: !ui.noPassword
                width: parent.width
                height: 46
                radius: 23
                color: "#1affffff"
                border.color: password.activeFocus ? ui.accent : ui.line
                border.width: password.activeFocus ? 2 : 1

                TextInput {
                    id: password
                    anchors { fill: parent; leftMargin: 20; rightMargin: 52 }
                    verticalAlignment: TextInput.AlignVCenter
                    clip: true
                    color: "white"
                    font.family: "Inter"
                    font.pixelSize: 15
                    echoMode: TextInput.Password
                    passwordCharacter: "●"
                    readOnly: ui.busy
                    Accessible.name: "Password"
                    onAccepted: ui.submit()
                    onTextEdited: { root.notification = ""; idle.restart() }

                    Label { anchors.verticalCenter: parent.verticalCenter; visible: !password.text; text: "Password"; color: ui.muted }
                }

                Rectangle {
                    anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter }
                    width: 36
                    height: 36
                    radius: 18
                    color: enterArea.containsMouse ? "#9184ff" : ui.accent
                    opacity: ui.busy ? 0.5 : 1
                    Accessible.role: Accessible.Button
                    Accessible.name: "Unlock"
                    Label { anchors.centerIn: parent; text: "→"; font.pixelSize: 18 }
                    MouseArea { id: enterArea; anchors.fill: parent; hoverEnabled: true; onClicked: ui.submit() }
                }
            }

            Rectangle {
                id: unlock
                visible: ui.noPassword
                width: parent.width
                height: 46
                radius: 23
                color: unlockArea.containsMouse ? "#9184ff" : ui.accent
                border.color: activeFocus ? "white" : "transparent"
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Unlock"
                Keys.onReturnPressed: ui.submit()
                Keys.onEnterPressed: ui.submit()
                Keys.onSpacePressed: ui.submit()
                Label { anchors.centerIn: parent; text: "Unlock"; font.pixelSize: 15; font.weight: Font.DemiBold }
                MouseArea { id: unlockArea; anchors.fill: parent; hoverEnabled: true; onClicked: ui.submit() }
            }

            Label {
                width: parent.width
                height: Math.max(18, implicitHeight)
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: root.notification ? "#ff8a8e" : "#ffd479"
                text: root.notification || (capsLock.locked && !ui.noPassword ? "Caps Lock is on" : "")
            }
        }
    }

    Row {
        anchors { right: parent.right; bottom: parent.bottom; margins: 24 }
        spacing: 10
        Pill { text: "Switch user"; visible: session.canSwitchUser; onActivated: session.switchUser() }
        Pill { text: "Sleep"; visible: session.canSuspend; onActivated: session.suspend() }
    }

    Component.onCompleted: forceActiveFocus()
}
