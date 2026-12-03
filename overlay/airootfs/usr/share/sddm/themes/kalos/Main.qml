// KalOS login screen (SDDM). Preview in a running system with:
//   sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/kalos
import QtQuick

Rectangle {
    id: root
    width: 1280
    height: 800
    color: "#12141d"

    readonly property color accent: "#7c6cff"
    readonly property color glass: "#b8151723"
    readonly property color line: "#26ffffff"
    readonly property color muted: "#a9adc4"
    property date now: new Date()
    property int userIndex: Math.max(0, userModel.lastIndex)
    property int sessionIndex: Math.max(0, sessionModel.lastIndex)
    property string message: ""
    property bool busy: false

    // The chosen user, read from the model through the delegates below
    readonly property var user: users.count > userIndex ? users.itemAt(userIndex) : null
    readonly property var session: sessions.count > sessionIndex ? sessions.itemAt(sessionIndex) : null

    // Accounts without a password, listed at boot in theme.conf.user (see usr/lib/kalos/login/prepare).
    property bool askAnyway: false  // set when the list turns out to be out of date
    readonly property bool noPassword: !askAnyway && !!user
        && String(config.Passwordless || "").split(" ").indexOf(user.name) >= 0
    onUserIndexChanged: askAnyway = false
    onNoPasswordChanged: if (noPassword) enterOnly.forceActiveFocus(); else password.forceActiveFocus()

    Repeater {
        id: users
        model: userModel
        delegate: Item {
            required property string name
            required property string realName
            visible: false
        }
    }
    Repeater {
        id: sessions
        model: sessionModel
        delegate: Item {
            required property string name
            visible: false
        }
    }

    function signIn() {
        if (!user || busy) return
        message = ""
        busy = true
        sddm.login(user.name, noPassword ? "" : password.text, sessionIndex)
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            root.message = root.noPassword ? "This account needs a password." : "That password did not work."
            root.askAnyway = true
            password.text = ""
            password.forceActiveFocus()
            shake.restart()
        }
        function onInformationMessage(text) { root.message = text }
    }

    Timer { interval: 1000; repeat: true; running: true; onTriggered: root.now = new Date() }

    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/kalos-aurora.svg"
        sourceSize: Qt.size(root.width, root.height)
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle { anchors.fill: parent; color: "#40000000" }

    component Label: Text {
        color: "white"
        font.family: "Inter"
        font.pixelSize: 14
        renderType: Text.NativeRendering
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
        color: area.containsMouse ? "#d0262940" : root.glass
        border.color: activeFocus ? "white" : root.line
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: text
        Keys.onReturnPressed: activated()
        Keys.onEnterPressed: activated()
        Keys.onSpacePressed: activated()
        Label { id: caption; anchors.centerIn: parent; text: pill.text; font.pixelSize: 13 }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: pill.activated() }
    }

    // ---- brand
    Row {
        anchors { left: parent.left; top: parent.top; margins: 24 }
        spacing: 10
        Image { source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"; sourceSize: Qt.size(30, 30) }
        Label { text: "KalOS"; font.pixelSize: 20; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
    }

    // ---- clock and sign-in card, centred together
    Column {
        anchors.centerIn: parent
        spacing: 28

        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(root.now, "HH:mm")
                font.pixelSize: 84
                font.weight: Font.DemiBold
            }
            Label {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(root.now, "dddd d MMMM")
                font.pixelSize: 18
                opacity: 0.85
            }
        }

        Rectangle {
            id: card
            anchors.horizontalCenter: parent.horizontalCenter
            width: 360
            height: form.implicitHeight + 56
            radius: 24
            color: root.glass
            border.color: root.line
            transform: Translate { id: nudge }

            SequentialAnimation {
                id: shake
                NumberAnimation { target: nudge; property: "x"; to: -10; duration: 50 }
                NumberAnimation { target: nudge; property: "x"; to: 10; duration: 80 }
                NumberAnimation { target: nudge; property: "x"; to: -6; duration: 70 }
                NumberAnimation { target: nudge; property: "x"; to: 0; duration: 60 }
            }

            Column {
                id: form
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 28 }
                spacing: 14

                Item {
                    width: parent.width
                    height: 84

                    Rectangle {
                        anchors.centerIn: parent
                        width: 84
                        height: 84
                        radius: 42
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#9a8cff" }
                            GradientStop { position: 1; color: "#4f8ef7" }
                        }
                        Label {
                            anchors.centerIn: parent
                            text: root.user ? (root.user.realName || root.user.name).charAt(0).toUpperCase() : ""
                            font.pixelSize: 36
                            font.weight: Font.DemiBold
                        }
                    }
                    // other accounts, only when there is more than one
                    Pill {
                        visible: users.count > 1
                        anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                        text: "‹"
                        onActivated: { root.userIndex = (root.userIndex + users.count - 1) % users.count; password.text = ""; root.message = "" }
                    }
                    Pill {
                        visible: users.count > 1
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        text: "›"
                        onActivated: { root.userIndex = (root.userIndex + 1) % users.count; password.text = ""; root.message = "" }
                    }
                }

                Label {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: root.user ? root.user.realName || root.user.name : "No accounts"
                    font.pixelSize: 19
                    font.weight: Font.DemiBold
                }

                Rectangle {
                    id: enterOnly
                    visible: root.noPassword
                    width: parent.width
                    height: 46
                    radius: 23
                    color: onlyArea.containsMouse ? "#9184ff" : root.accent
                    border.color: activeFocus ? "white" : "transparent"
                    opacity: root.busy ? 0.5 : 1
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Sign in"
                    Keys.onReturnPressed: root.signIn()
                    Keys.onEnterPressed: root.signIn()
                    Keys.onSpacePressed: root.signIn()
                    Label { anchors.centerIn: parent; text: "Sign in"; font.pixelSize: 15; font.weight: Font.DemiBold }
                    MouseArea { id: onlyArea; anchors.fill: parent; hoverEnabled: true; onClicked: root.signIn() }
                }

                Rectangle {
                    visible: !root.noPassword
                    width: parent.width
                    height: 46
                    radius: 23
                    color: "#1affffff"
                    border.color: password.activeFocus ? root.accent : root.line
                    border.width: password.activeFocus ? 2 : 1

                    TextInput {
                        id: password
                        anchors { fill: parent; leftMargin: 20; rightMargin: 52 }
                        verticalAlignment: TextInput.AlignVCenter
                        clip: true
                        focus: true
                        color: "white"
                        font.family: "Inter"
                        font.pixelSize: 15
                        echoMode: TextInput.Password
                        passwordCharacter: "●"
                        enabled: !root.busy
                        Accessible.name: "Password"
                        KeyNavigation.tab: enter
                        onAccepted: root.signIn()
                        onTextEdited: root.message = ""

                        Label { anchors.verticalCenter: parent.verticalCenter; visible: !password.text; text: "Password"; color: root.muted }
                    }

                    Rectangle {
                        id: enter
                        anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter }
                        width: 36
                        height: 36
                        radius: 18
                        color: enterArea.containsMouse ? "#9184ff" : root.accent
                        border.color: activeFocus ? "white" : "transparent"
                        opacity: root.busy ? 0.5 : 1
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: "Sign in"
                        Keys.onReturnPressed: root.signIn()
                        Keys.onSpacePressed: root.signIn()
                        Label { anchors.centerIn: parent; text: "→"; font.pixelSize: 18 }
                        MouseArea { id: enterArea; anchors.fill: parent; hoverEnabled: true; onClicked: root.signIn() }
                    }
                }

                Label {
                    width: parent.width
                    height: Math.max(18, implicitHeight)
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    font.pixelSize: 12
                    color: root.message ? "#ff8a8e" : "#ffd479"
                    text: root.message || (root.busy ? "" : keyboard.capsLock ? "Caps Lock is on" : "")
                }
            }
        }
    }

    // ---- session and keyboard, bottom left
    Row {
        anchors { left: parent.left; bottom: parent.bottom; margins: 24 }
        spacing: 10
        Pill {
            text: "Session: " + (root.session ? root.session.name : "KalOS")
            onActivated: if (sessions.count > 1) root.sessionIndex = (root.sessionIndex + 1) % sessions.count
        }
        Pill {
            visible: keyboard.layouts.length > 0
            text: keyboard.layouts.length > 0 ? keyboard.layouts[keyboard.currentLayout].shortName.toUpperCase() : ""
            onActivated: keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length
        }
    }

    // ---- power, bottom right
    Row {
        anchors { right: parent.right; bottom: parent.bottom; margins: 24 }
        spacing: 10
        Pill { text: "Sleep"; visible: sddm.canSuspend; onActivated: sddm.suspend() }
        Pill { text: "Restart"; visible: sddm.canReboot; onActivated: sddm.reboot() }
        Pill { text: "Shut down"; visible: sddm.canPowerOff; onActivated: sddm.powerOff() }
    }

    Component.onCompleted: if (noPassword) enterOnly.forceActiveFocus(); else password.forceActiveFocus()
}
