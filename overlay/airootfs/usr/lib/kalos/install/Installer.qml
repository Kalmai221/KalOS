// Install KalOS: Try or install, then disk, account, region, check, progress.
// "install" is gui.py.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../common"

ApplicationWindow {
    id: win
    width: 780
    height: 600
    minimumWidth: 700
    minimumHeight: 540
    visible: true
    visibility: install.installerOnly ? Window.FullScreen : Window.AutomaticVisibility
    title: "Install KalOS"
    color: "#15161f"
    font.family: "Inter"
    font.pixelSize: 13

    readonly property color accent: "#7c6cff"
    readonly property color ink: "#eef0f8"
    readonly property color muted: "#959bb0"
    readonly property color danger: "#ff8a8e"

    property int step: 0  // 0 welcome, 1 disk, 2 account, 3 region, 4 apps, 5 check
    property var c: Object.assign({}, install.defaults)
    property string repeat: ""
    property int category: 0
    property var alert: null       // {title, text} shown in a box
    property bool showDetails: false
    property int seconds: 0
    // what the engine is doing, by how far along it is
    readonly property var stages: [
        {from: 0, name: "Preparing the disk"}, {from: 10, name: install.downloads ? "Downloading KalOS" : "Copying KalOS"}, {from: 76, name: "Writing your settings"},
        {from: 82, name: "Creating your account"}, {from: 84, name: "Preparing the system to start"},
        {from: 93, name: "Adding your apps"}, {from: 96, name: "Making the disk bootable"}]
    function clock(s) { return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }
    Timer { interval: 1000; repeat: true; running: win.busy; onTriggered: win.seconds = install.elapsed() }
    property bool noPasswordAccepted: false
    property bool eraseAccepted: false
    property string problem: ""
    readonly property bool busy: install.state === "working"
    readonly property var names: ["Disk", "Account", "Region", "Apps", "Check"]

    function set(key, value) {
        const next = Object.assign({}, c)
        next[key] = value
        c = next
        problem = ""
    }
    function disk() { return install.disks.find(d => d.path === c.disk) }

    readonly property var allApps: install.catalogue.reduce((list, group) => list.concat(group.apps), [])
    readonly property var downloads: allApps.filter(a => !a.included && (c.apps || []).includes(a.id))
    readonly property var removals: allApps.filter(a => a.included && !(c.apps || []).includes(a.id))
    function flipApp(id) {
        const list = Array.from(c.apps)
        const at = list.indexOf(id)
        if (at < 0) list.push(id)
        else list.splice(at, 1)
        set("apps", list)
    }

    // What stops us leaving the current step
    function missing() {
        const all = install.problems(c).split("\n")
        const about = words => all.find(s => words.some(w => s.startsWith(w) || s.includes(w))) || ""
        if (step === 1) return about(["Choose a disk", "/dev/", "file system"])
        if (step === 2) {
            const found = about(["User name", "reserved", "Your name", "password cannot", "Computer name"])
            if (found) return found
            if (c.password !== repeat) return "The two passwords are not the same."
            if (!c.password && !noPasswordAccepted) return "Set a password, or tick the box to have none."
            return ""
        }
        if (step === 3) return about(["time zone", "language", "keyboard"])
        return ""
    }
    function next() {
        problem = missing()
        if (problem) return
        if (step === 4) {
            const space = install.storageProblem(c)
            if (space) {
                alert = {title: "Not enough storage", text: space.replace("Not enough storage: ", "") + " Untick some apps, or go back and choose a bigger disk."}
                return
            }
        }
        step += 1
        eraseAccepted = false
        if (step === 4) install.checkOnline()
        if (step === 5) install.check(c)
    }

    // no desktop to tell us: keep looking for the network until it is there
    property string joining: ""  // the Wi-Fi network whose password is being asked for
    property bool hidden: false  // joining a network that does not announce its name
    property bool showNetwork: false
    Timer {
        interval: 5000; repeat: true; triggeredOnStart: true
        running: win.step === 0 && install.state === ""
        onTriggered: { if (install.installerOnly) install.scanNetworks(false); else install.checkOnline() }
    }

    // the window cannot be closed while a disk is being written
    onClosing: close => { if (busy) close.accepted = false }

    component Words: Text {
        color: win.ink
        font.family: "Inter"
        font.pixelSize: 13
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    component Action: AbstractButton {
        id: action
        property bool primary: false
        implicitHeight: 38
        leftPadding: 22
        rightPadding: 22
        opacity: enabled ? 1 : 0.45
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 12
            color: action.primary ? (action.hovered ? "#9184ff" : win.accent) : action.hovered ? "#26ffffff" : "#16ffffff"
            border.width: action.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: Words {
            text: action.text; font.weight: Font.DemiBold; wrapMode: Text.NoWrap
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
    }

    component Card: AbstractButton {
        id: card
        property string heading
        property string about
        property bool chosen: false
        Layout.fillWidth: true
        implicitHeight: inside.implicitHeight + 28
        opacity: enabled ? 1 : 0.45
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 16
            color: card.chosen ? Qt.alpha(win.accent, 0.22) : card.hovered ? "#272a3d" : "#1e2030"
            border.width: card.chosen || card.visualFocus ? 2 : 1
            border.color: card.chosen ? win.accent : card.visualFocus ? "white" : "#14ffffff"
        }
        contentItem: Item {
            Column {
                id: inside
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                spacing: 4
                Words { width: parent.width; text: card.heading; font.pixelSize: 15; font.weight: Font.DemiBold }
                Words { width: parent.width; text: card.about; color: win.muted }
            }
        }
    }

    component Field: ColumnLayout {
        id: field
        property alias label: caption.text
        property alias text: input.text
        property alias hint: input.placeholderText
        property bool secret: false
        signal edited(string value)
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        spacing: 5
        Words { id: caption; color: win.muted; font.pixelSize: 11 }
        TextField {
            id: input
            Layout.fillWidth: true
            implicitHeight: 36
            leftPadding: 12
            color: win.ink
            placeholderTextColor: "#6b7086"
            selectionColor: win.accent
            echoMode: field.secret ? TextInput.Password : TextInput.Normal
            Accessible.name: caption.text
            onTextEdited: field.edited(text)
            onAccepted: win.next()
            background: Rectangle { radius: 11; color: "#12ffffff"; border.color: input.activeFocus ? win.accent : "transparent" }
        }
    }

    component Tick: CheckBox {
        id: tick
        Layout.fillWidth: true
        spacing: 10
        indicator: Rectangle {
            x: 0; y: (tick.height - height) / 2
            width: 20; height: 20; radius: 6
            color: tick.checked ? win.accent : "#18ffffff"
            border.color: tick.visualFocus ? "white" : "#33ffffff"
            Words { anchors.centerIn: parent; visible: tick.checked; text: "✓"; font.pixelSize: 13 }
        }
        contentItem: Words { leftPadding: 30; text: tick.text; verticalAlignment: Text.AlignVCenter }
    }

    // A long list with a box to narrow it down
    component Chooser: ColumnLayout {
        id: chooser
        property string label
        property var items: []
        property string value
        signal picked(string value)
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1
        spacing: 5
        Words { text: chooser.label + ":  " + chooser.value.replace(/_/g, " "); color: win.muted; font.pixelSize: 11 }
        TextField {
            id: filter
            Layout.fillWidth: true
            implicitHeight: 34
            leftPadding: 12
            color: win.ink
            placeholderText: "Search"
            placeholderTextColor: "#6b7086"
            background: Rectangle { radius: 11; color: "#12ffffff"; border.color: filter.activeFocus ? win.accent : "transparent" }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 12
            color: "#1e2030"
            ListView {
                anchors { fill: parent; margins: 4 }
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                model: chooser.items.filter(i => i.toLowerCase().includes(filter.text.trim().toLowerCase().replace(/ /g, "_")))
                delegate: AbstractButton {
                    id: line
                    required property string modelData
                    width: ListView.view.width
                    implicitHeight: 30
                    onClicked: chooser.picked(modelData)
                    background: Rectangle {
                        radius: 8
                        color: chooser.value === line.modelData ? Qt.alpha(win.accent, 0.3) : line.hovered ? "#12ffffff" : "transparent"
                    }
                    contentItem: Words { leftPadding: 8; text: line.modelData.replace(/_/g, " "); verticalAlignment: Text.AlignVCenter }
                }
            }
        }
    }

    ColumnLayout {
        // a column in the middle, also when it has the whole screen
        anchors.centerIn: parent
        width: Math.min(parent.width, 820) - 56
        height: Math.min(parent.height, 680) - 56
        spacing: 16

        // ---------------- step bar
        RowLayout {
            visible: win.step > 0 && install.state === ""
            spacing: 8
            Repeater {
                model: win.names
                delegate: ColumnLayout {
                    required property string modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 5
                    Rectangle { Layout.fillWidth: true; height: 4; radius: 2; color: index < win.step ? win.accent : "#22ffffff" }
                    Words { text: modelData; font.pixelSize: 11; color: index === win.step - 1 ? win.ink : win.muted }
                }
            }
        }

        // ---------------- welcome
        ColumnLayout {
            visible: win.step === 0 && install.state === "" && !win.showNetwork
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
            Item { Layout.fillHeight: true; Layout.fillWidth: true }  // keeps the column wide, so things stay centred
            Image { Layout.alignment: Qt.AlignHCenter; source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"; sourceSize: Qt.size(88, 88) }
            Words { Layout.alignment: Qt.AlignHCenter; text: "Welcome to KalOS"; font.pixelSize: 26; font.weight: Font.DemiBold }
            Words {
                Layout.alignment: Qt.AlignHCenter
                text: install.installerOnly ? "KalOS " + install.version + " installer. Nothing on this computer has been changed."
                    : "You are running KalOS from the live system. Nothing on this computer has been changed."
                color: win.muted
            }
            Item { implicitHeight: 8 }
            RowLayout {
                visible: !install.installerOnly
                spacing: 14
                Card {
                    Layout.preferredWidth: 1
                    heading: "Try KalOS first"
                    about: "Look around without installing. Changes are lost when you restart. Install later from the desktop icon."
                    onClicked: Qt.quit()
                }
                Card {
                    Layout.preferredWidth: 1
                    heading: "Install KalOS"
                    about: "Put KalOS on a disk in this computer. The whole disk is erased."
                    onClicked: { install.rescan(); win.step = 1 }
                }
            }

            // ---- without a desktop: the network, then install
            Words {
                visible: install.installerOnly
                Layout.alignment: Qt.AlignHCenter
                color: install.online ? "#7ee0b0" : win.muted
                text: install.online ? "✓  Connected to the internet"
                    : install.downloads ? "Not connected. KalOS is downloaded while installing, so connect first."
                    : "Not connected. KalOS installs without internet; extra apps need it."
            }
            RowLayout {
                visible: install.installerOnly
                Layout.alignment: Qt.AlignHCenter
                spacing: 12
                Action { text: "Shut down"; onClicked: install.shutDown() }
                Action {
                    text: "Network: Wi-Fi and Ethernet"
                    primary: !install.online && install.downloads
                    onClicked: { win.showNetwork = true; install.scanNetworks(true) }
                }
                Action {
                    text: "Install KalOS"
                    primary: install.online || !install.downloads
                    enabled: install.online || !install.downloads
                    onClicked: { install.rescan(); win.step = 1 }
                }
            }
            Item { Layout.fillHeight: true }
        }

        // ---------------- network (installer and offline ISOs: there is no desktop to do this)
        ColumnLayout {
            visible: win.showNetwork && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            Words { text: "Network"; font.pixelSize: 24; font.weight: Font.DemiBold }
            Words {
                color: install.online ? "#7ee0b0" : win.muted
                text: install.online ? "✓  Connected to the internet" : "Not connected to the internet"
            }
            Words { text: "ETHERNET"; font.pixelSize: 11; font.weight: Font.DemiBold; color: win.muted; Layout.topMargin: 6 }
            Words { visible: install.ports.length === 0; color: win.muted; text: "No Ethernet port found." }
            Repeater {
                model: install.ports
                delegate: Rectangle {
                    id: port
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: 48
                    radius: 12
                    color: "#1e2030"
                    RowLayout {
                        anchors { fill: parent; leftMargin: 14; rightMargin: 6 }
                        spacing: 12
                        Words { text: port.modelData.device; font.weight: Font.DemiBold }
                        Words { Layout.fillWidth: true; text: port.modelData.text; color: port.modelData.connected ? "#7ee0b0" : win.muted }
                        Action { visible: port.modelData.ready; enabled: !install.joining; text: "Connect"; onClicked: install.connectWired(port.modelData.device) }
                    }
                }
            }
            RowLayout {
                Layout.topMargin: 6
                spacing: 10
                Words { Layout.fillWidth: true; text: "WI-FI"; font.pixelSize: 11; font.weight: Font.DemiBold; color: win.muted }
                Action { visible: install.hasWifi; text: "Hidden network…"; onClicked: { win.hidden = true; win.joining = ""; hiddenName.text = ""; wifiPassword.text = ""; hiddenName.forceActiveFocus() } }
                Action { visible: install.hasWifi; enabled: !install.scanning; text: install.scanning ? "Searching…" : "Search again"; onClicked: install.scanNetworks(true) }
            }
            Words {
                visible: !install.hasWifi || install.networks.length === 0
                color: win.muted
                text: !install.hasWifi ? "No Wi-Fi adapter found." : install.scanning ? "Searching for networks…" : "No networks found. Move closer to the router and search again."
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: install.hasWifi && install.networks.length > 0
                radius: 12
                color: "#1e2030"
                ListView {
                    anchors { fill: parent; margins: 6 }
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    model: install.networks
                    delegate: AbstractButton {
                        id: network
                        required property var modelData
                        width: ListView.view.width
                        implicitHeight: 36
                        Keys.onReturnPressed: clicked()
                        onClicked: {
                            win.hidden = false
                            if (modelData.active) return
                            if (modelData.secure) { win.joining = modelData.ssid; wifiPassword.text = ""; wifiPassword.forceActiveFocus() }
                            else { win.joining = ""; install.joinWifi(modelData.ssid, "", false) }
                        }
                        background: Rectangle {
                            radius: 9
                            color: win.joining === network.modelData.ssid ? Qt.alpha(win.accent, 0.3) : network.hovered ? "#14ffffff" : "transparent"
                            border.width: network.visualFocus ? 2 : 0
                            border.color: "white"
                        }
                        contentItem: RowLayout {
                            Words { Layout.leftMargin: 10; Layout.fillWidth: true; text: network.modelData.ssid; elide: Text.ElideRight; wrapMode: Text.NoWrap }
                            Words { color: network.modelData.active ? "#7ee0b0" : win.muted; font.pixelSize: 11; text: network.modelData.active ? "Connected" : network.modelData.secure ? "Password" : "Open" }
                            Words { Layout.rightMargin: 10; Layout.preferredWidth: 38; color: win.muted; font.pixelSize: 11; text: network.modelData.signal + "%" }
                        }
                    }
                }
            }
            Item { Layout.fillHeight: true; visible: !install.hasWifi || install.networks.length === 0 }
            RowLayout {
                visible: win.hidden || win.joining !== ""
                Layout.fillWidth: true
                spacing: 10
                TextField {
                    id: hiddenName
                    visible: win.hidden
                    Layout.fillWidth: true
                    implicitHeight: 38
                    leftPadding: 12
                    color: win.ink
                    placeholderText: "Network name"
                    placeholderTextColor: "#6b7086"
                    background: Rectangle { radius: 11; color: "#12ffffff"; border.color: hiddenName.activeFocus ? win.accent : "transparent" }
                }
                TextField {
                    id: wifiPassword
                    Layout.fillWidth: true
                    implicitHeight: 38
                    leftPadding: 12
                    color: win.ink
                    echoMode: TextInput.Password
                    placeholderText: win.hidden ? "Password (empty if open)" : "Password for " + win.joining
                    placeholderTextColor: "#6b7086"
                    onAccepted: connectButton.clicked()
                    background: Rectangle { radius: 11; color: "#12ffffff"; border.color: wifiPassword.activeFocus ? win.accent : "transparent" }
                }
                Action {
                    id: connectButton
                    text: "Connect"
                    primary: true
                    enabled: !install.joining && (win.hidden ? hiddenName.text !== "" : wifiPassword.text.length >= 8)
                    onClicked: if (enabled) install.joinWifi(win.hidden ? hiddenName.text : win.joining, wifiPassword.text, win.hidden)
                }
            }
            Words { visible: install.wifiMessage !== ""; color: install.joining ? win.muted : win.danger; text: install.wifiMessage }
            Action { text: "Back"; onClicked: { win.showNetwork = false; win.joining = ""; win.hidden = false } }
        }

        // ---------------- disk
        ColumnLayout {
            visible: win.step === 1 && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            Words { text: "Where should KalOS go?"; font.pixelSize: 22; font.weight: Font.DemiBold }
            Words { text: "The disk you choose is erased completely. Installing beside another system is not supported yet."; color: win.muted; Layout.fillWidth: true }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 8
                model: install.disks
                delegate: Card {
                    required property var modelData
                    width: ListView.view.width
                    opacity: modelData.problem === "" ? 1 : 0.6
                    heading: modelData.model + "  ·  " + modelData.sizeText
                    about: modelData.path + (modelData.removable ? "  ·  removable" : "") + (modelData.problem ? "  ·  " + modelData.problem : "")
                    chosen: win.c.disk === modelData.path
                    onClicked: {
                        if (modelData.problem === "") win.set("disk", modelData.path)
                        else win.alert = {title: modelData.problem.startsWith("Too small") ? "Not enough storage" : "This disk cannot be used",
                                          text: modelData.model + " (" + modelData.path + ", " + modelData.sizeText + "): " + modelData.problem + "."}
                    }
                }
                footer: Item {
                    width: ListView.view.width
                    visible: !install.disks.some(d => d.problem === "")
                    height: visible ? 96 : 0
                    Rectangle {
                        anchors { fill: parent; topMargin: 8 }
                        radius: 16
                        color: "#33e5484d"
                        border.color: "#e5484d"
                        Column {
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
                            spacing: 4
                            Words { width: parent.width; font.pixelSize: 15; font.weight: Font.DemiBold
                                text: install.disks.length === 0 ? "No disk found" : "No disk has enough room or is free to use" }
                            Words { width: parent.width; color: "#ffd0d2"
                                text: "KalOS needs a disk of at least 20 GB that nothing else is using. Connect one, then press Rescan." }
                        }
                    }
                }
            }
            RowLayout {
                spacing: 10
                Card { Layout.preferredWidth: 1; heading: "ext4"; about: "Simple and reliable"; chosen: win.c.filesystem === "ext4"; onClicked: win.set("filesystem", "ext4") }
                Card { Layout.preferredWidth: 1; heading: "btrfs"; about: "Compression and snapshots"; chosen: win.c.filesystem === "btrfs"; onClicked: win.set("filesystem", "btrfs") }
                Action { text: "Rescan"; onClicked: install.rescan() }
            }
        }

        // ---------------- account
        ColumnLayout {
            visible: win.step === 2 && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            Words { text: "Your account"; font.pixelSize: 22; font.weight: Font.DemiBold }
            RowLayout {
                spacing: 14
                Field {
                    label: "Your name"
                    text: win.c.fullname
                    onEdited: v => {
                        const suggested = (win.c.fullname.split(" ")[0] || "").toLowerCase().replace(/[^a-z0-9]/g, "")
                        const follow = win.c.username === suggested
                        win.set("fullname", v)
                        if (follow) win.set("username", (v.split(" ")[0] || "").toLowerCase().replace(/[^a-z0-9]/g, ""))
                    }
                }
                Field { label: "User name"; text: win.c.username; hint: "lower case"; onEdited: v => win.set("username", v) }
            }
            RowLayout {
                spacing: 14
                Field { label: "Password"; secret: true; text: win.c.password; onEdited: v => win.set("password", v) }
                Field { label: "Repeat password"; secret: true; text: win.repeat; onEdited: v => { win.repeat = v; win.problem = "" } }
            }
            Tick {
                visible: win.c.password === ""
                text: "No password. Anyone at this computer can sign in and make administrator changes."
                checked: win.noPasswordAccepted
                onToggled: { win.noPasswordAccepted = checked; win.problem = "" }
            }
            Tick { text: "Sign in automatically at start-up"; checked: win.c.autologin; onToggled: win.set("autologin", checked) }
            RowLayout {
                spacing: 14
                Field { label: "Computer name"; text: win.c.hostname; onEdited: v => win.set("hostname", v) }
                Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
            }
            Item { Layout.fillHeight: true }
        }

        // ---------------- region
        ColumnLayout {
            visible: win.step === 3 && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            Words { text: "Where are you?"; font.pixelSize: 22; font.weight: Font.DemiBold }
            RowLayout {
                Layout.fillHeight: true
                spacing: 14
                Chooser { label: "Time zone"; items: win.step === 3 ? install.zones : []; value: win.c.timezone; onPicked: v => win.set("timezone", v) }
                Chooser { label: "Language"; items: win.step === 3 ? install.languages : []; value: win.c.locale; onPicked: v => win.set("locale", v) }
            }
            Words { text: "Keyboard"; color: win.muted; font.pixelSize: 11 }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: install.keyboards
                    delegate: Action {
                        required property var modelData
                        implicitHeight: 32
                        leftPadding: 12
                        rightPadding: 12
                        text: modelData.name
                        primary: win.c.keyboard === modelData.id
                        onClicked: win.set("keyboard", modelData.id)
                    }
                }
            }
        }

        // ---------------- apps
        ColumnLayout {
            visible: win.step === 4 && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8
            Words { text: "Choose your apps"; font.pixelSize: 22; font.weight: Font.DemiBold }
            Words {
                Layout.fillWidth: true
                color: !install.online && win.downloads.length > 0 ? win.danger : win.muted
                text: !install.online && win.downloads.length > 0
                    ? "No internet connection: the apps marked “download” cannot be added. Connect from the top bar, or untick them."
                    : "Browsers and other extra apps are downloaded while installing. Included apps stay unless you untick them."
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 12

                // categories, with how many are ticked in each
                ColumnLayout {
                    Layout.fillHeight: true
                    Layout.preferredWidth: 180
                    Layout.maximumWidth: 180
                    spacing: 3
                    Repeater {
                        model: install.catalogue
                        delegate: AbstractButton {
                            id: tab
                            required property var modelData
                            required property int index
                            readonly property int ticked: modelData.apps.filter(a => (win.c.apps || []).includes(a.id)).length
                            Layout.fillWidth: true
                            implicitHeight: 36
                            Accessible.name: modelData.title
                            onClicked: { win.category = index; appList.contentY = 0 }
                            Keys.onReturnPressed: clicked()
                            background: Rectangle {
                                radius: 11
                                color: win.category === tab.index ? Qt.alpha(win.accent, 0.25) : tab.hovered ? "#12ffffff" : "transparent"
                                border.color: tab.visualFocus ? "white" : "transparent"
                            }
                            contentItem: RowLayout {
                                Words { text: tab.modelData.title; font.pixelSize: 12; Layout.leftMargin: 8; Layout.fillWidth: true; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                                Words { text: tab.ticked > 0 ? tab.ticked : ""; color: win.accent; font.weight: Font.DemiBold; Layout.rightMargin: 8 }
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                }

                Flickable {
                    id: appList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentHeight: tiles.implicitHeight
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    Column {
                        id: tiles
                        width: appList.width - 12
                        spacing: 6
                        Repeater {
                            model: win.step === 4 ? install.catalogue[win.category].apps : []
                            delegate: AbstractButton {
                                        id: tile
                                        required property var modelData
                                        readonly property bool on: (win.c.apps || []).includes(modelData.id)
                                        width: tiles.width
                                        height: 50
                                        Accessible.role: Accessible.CheckBox
                                        Accessible.checked: on
                                        Accessible.name: modelData.name
                                        onClicked: win.flipApp(modelData.id)
                                        Keys.onReturnPressed: clicked()
                                        background: Rectangle {
                                            radius: 12
                                            color: tile.on ? Qt.alpha(win.accent, 0.2) : tile.hovered ? "#272a3d" : "#1e2030"
                                            border.color: tile.visualFocus ? "white" : tile.on ? win.accent : "#14ffffff"
                                        }
                                        contentItem: RowLayout {
                                            spacing: 10
                                            Rectangle {
                                                Layout.leftMargin: 8
                                                width: 20; height: 20; radius: 6
                                                color: tile.on ? win.accent : "#18ffffff"
                                                Words { anchors.centerIn: parent; visible: tile.on; text: "✓" }
                                            }
                                            ColumnLayout {
                                                spacing: 0
                                                Layout.fillWidth: true
                                                Words { text: tile.modelData.name; font.weight: Font.DemiBold; elide: Text.ElideRight; wrapMode: Text.NoWrap; Layout.fillWidth: true }
                                                Words { text: tile.modelData.about; color: win.muted; font.pixelSize: 11; elide: Text.ElideRight; wrapMode: Text.NoWrap; Layout.fillWidth: true }
                                            }
                                            Words {
                                                Layout.rightMargin: 8
                                                text: tile.modelData.included ? "included" : (tile.modelData.source === "aur" ? "AUR\n" : "download\n") + tile.modelData.size + " MB"
                                                horizontalAlignment: Text.AlignRight
                                                color: win.muted
                                                font.pixelSize: 10
                                            }
                                        }
                            }
                        }
                    }
                }
            }
            Words {
                Layout.fillWidth: true
                font.pixelSize: 11
                color: win.muted
                text: (win.downloads.length ? win.downloads.length + " to download, about " + win.downloads.reduce((n, a) => n + a.size, 0) + " MB.  " : "")
                    + "“AUR” apps are community-made build scripts that run without review."
            }
        }

        // ---------------- check
        ColumnLayout {
            visible: win.step === 5 && install.state === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            Words { text: "Ready to install"; font.pixelSize: 22; font.weight: Font.DemiBold }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: facts.implicitHeight + 28
                radius: 16
                color: "#1e2030"
                GridLayout {
                    id: facts
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                    columns: 2
                    columnSpacing: 20
                    rowSpacing: 8
                    Repeater {
                        model: {
                            const d = win.disk()
                            return ["Disk", d ? d.model + " · " + d.sizeText + " · " + d.path : "", "File system", win.c.filesystem,
                                    "Account", (win.c.fullname || win.c.username) + " (" + win.c.username + ")",
                                    "Password", win.c.password ? "Set" : "None", "Sign in", win.c.autologin ? "Automatic" : "Asks at start-up",
                                    "Computer name", win.c.hostname, "Time zone", win.c.timezone.replace(/_/g, " "),
                                    "Language", win.c.locale, "Keyboard", (install.keyboards.find(k => k.id === win.c.keyboard) || {}).name,
                                    "Apps to add", win.downloads.map(a => a.name).join(", ") || "None",
                                    "Apps to remove", win.removals.map(a => a.name).join(", ") || "None"]
                        }
                        delegate: Words {
                            required property var modelData
                            required property int index
                            text: modelData || ""
                            color: index % 2 === 0 ? win.muted : win.ink
                            Layout.fillWidth: index % 2 === 1
                        }
                    }
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Words { visible: install.checkList.length === 0; text: "Checking this computer…"; color: win.muted }
                Repeater {
                    model: install.checkList
                    delegate: Rectangle {
                        id: result
                        required property var modelData
                        readonly property bool bad: modelData.level !== "ok"
                        width: bad ? facts.width : Math.min(said.implicitWidth + 24, facts.width)
                        height: said.implicitHeight + 14
                        radius: 12
                        color: bad ? "#33d9822b" : "#1e2030"
                        border.color: bad ? "#d9822b" : "transparent"
                        Words {
                            id: said
                            x: 12; y: 7
                            width: result.width - 24
                            font.pixelSize: 11
                            text: (result.bad ? "⚠  " : "✓  ") + result.modelData.title + ": " + result.modelData.text
                        }
                    }
                }
            }
            Tick {
                text: "Erase everything on " + win.c.disk + ", including any other operating system and its files."
                checked: win.eraseAccepted
                onToggled: win.eraseAccepted = checked
            }
            Item { Layout.fillHeight: true }
        }

        // ---------------- installing
        ColumnLayout {
            visible: win.busy
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
            Words { text: "Installing KalOS"; font.pixelSize: 24; font.weight: Font.DemiBold }
            RowLayout {
                Words { text: install.status; color: win.muted; Layout.fillWidth: true }
                Words { text: Math.round(installBar.shown) + "%"; font.pixelSize: 28; font.weight: Font.DemiBold; color: win.accent }
            }
            SmoothBar {
                id: installBar
                Layout.fillWidth: true
                implicitHeight: 12
                value: install.percent
                active: win.busy
                from: "#7c6cff"
                to: "#4f8ef7"
            }
            Column {
                Layout.topMargin: 8
                spacing: 9
                Repeater {
                    model: win.stages
                    delegate: Row {
                        id: stage
                        required property var modelData
                        required property int index
                        readonly property int until: index + 1 < win.stages.length ? win.stages[index + 1].from : 101
                        readonly property bool done: install.percent >= until
                        readonly property bool now: !done && install.percent >= modelData.from
                        spacing: 12
                        Rectangle {
                            width: 20; height: 20; radius: 10
                            color: stage.done ? win.accent : "transparent"
                            border.width: stage.done ? 0 : 2
                            border.color: stage.now ? win.accent : "#33ffffff"
                            Words { anchors.centerIn: parent; visible: stage.done; text: "✓"; font.pixelSize: 12 }
                            Rectangle {
                                anchors.centerIn: parent
                                visible: stage.now
                                width: 8; height: 8; radius: 4
                                color: win.accent
                                SequentialAnimation on opacity {
                                    running: stage.now; loops: Animation.Infinite
                                    NumberAnimation { to: 0.2; duration: 600 }
                                    NumberAnimation { to: 1; duration: 600 }
                                }
                            }
                        }
                        Words { text: stage.modelData.name; color: stage.now ? win.ink : win.muted; font.weight: stage.now ? Font.DemiBold : Font.Normal }
                    }
                }
            }
            Words { visible: install.warnings !== ""; Layout.fillWidth: true; color: "#ffd479"; text: install.warnings }
            Item { Layout.fillHeight: true }
            Words { Layout.fillWidth: true; color: win.muted; text: "Time so far " + win.clock(win.seconds) + "  ·  Do not turn the computer off" }
        }

        // ---------------- finished
        ColumnLayout {
            visible: install.state === "done"
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
            Item { Layout.fillHeight: true }
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 76; height: 76; radius: 38
                color: "#2fa66a"
                Words { anchors.centerIn: parent; text: "✓"; font.pixelSize: 38 }
            }
            Words { Layout.alignment: Qt.AlignHCenter; text: "KalOS is installed"; font.pixelSize: 24; font.weight: Font.DemiBold }
            Words { Layout.alignment: Qt.AlignHCenter; color: win.muted; text: "Restart, and remove the KalOS USB stick or disc when the screen goes dark." }
            Words { visible: install.warnings !== ""; Layout.alignment: Qt.AlignHCenter; Layout.maximumWidth: 600; horizontalAlignment: Text.AlignHCenter; color: "#ffd479"; text: install.warnings }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 10
                Action { text: "Keep trying KalOS"; onClicked: Qt.quit() }
                Action { text: "Restart now"; primary: true; onClicked: install.restart() }
            }
            Item { Layout.fillHeight: true }
        }

        // ---------------- went wrong
        ColumnLayout {
            visible: install.state === "failed"
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
            Item { Layout.fillHeight: true; visible: !win.showDetails }
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 76; height: 76; radius: 38
                color: "#e5484d"
                Words { anchors.centerIn: parent; text: "!"; font.pixelSize: 40; font.weight: Font.Bold }
            }
            Words { Layout.alignment: Qt.AlignHCenter; text: install.failTitle; font.pixelSize: 24; font.weight: Font.DemiBold }
            Words { Layout.alignment: Qt.AlignHCenter; Layout.maximumWidth: 600; horizontalAlignment: Text.AlignHCenter; text: install.failAdvice }
            Words { Layout.alignment: Qt.AlignHCenter; Layout.maximumWidth: 600; horizontalAlignment: Text.AlignHCenter; color: win.danger
                text: install.errors.split("\n")[0]; font.pixelSize: 12 }
            ScrollView {
                visible: win.showDetails
                Layout.fillWidth: true
                Layout.fillHeight: true
                background: Rectangle { radius: 12; color: "#101120" }
                TextArea {
                    readOnly: true
                    text: install.details
                    textFormat: TextEdit.PlainText
                    color: win.muted
                    font.family: "monospace"
                    font.pixelSize: 11
                    wrapMode: TextEdit.WrapAnywhere
                    background: null
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 10
                Action { text: "Back"; onClicked: { win.showDetails = false; install.back() } }
                Action { visible: install.details !== ""; text: win.showDetails ? "Hide details" : "Show details"; onClicked: win.showDetails = !win.showDetails }
                Action { text: "Try again"; primary: true; onClicked: { win.showDetails = false; install.start(win.c) } }
            }
            Item { Layout.fillHeight: true; visible: !win.showDetails }
        }

        // ---------------- bottom row
        RowLayout {
            visible: win.step > 0 && install.state === ""
            spacing: 10
            Action { text: "Back"; onClicked: { win.step -= 1; win.problem = "" } }
            Words { text: win.problem; color: win.danger; Layout.fillWidth: true }
            Action { visible: win.step < 5; text: "Continue"; primary: true; onClicked: win.next() }
            Action {
                visible: win.step === 5
                text: "Erase disk and install"
                primary: true
                enabled: win.eraseAccepted
                onClicked: install.start(win.c)
            }
        }
    }

    Popup {
        anchors.centerIn: Overlay.overlay
        visible: !!win.alert
        modal: true
        width: 420
        padding: 24
        closePolicy: Popup.CloseOnEscape
        onClosed: win.alert = null
        background: Rectangle { radius: 20; color: "#1e2030"; border.color: "#e5484d" }
        contentItem: ColumnLayout {
            spacing: 12
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 54; height: 54; radius: 27
                color: "#e5484d"
                Words { anchors.centerIn: parent; text: "!"; font.pixelSize: 28; font.weight: Font.Bold }
            }
            Words { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: win.alert ? win.alert.title : ""; font.pixelSize: 18; font.weight: Font.DemiBold }
            Words { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; color: win.muted; text: win.alert ? win.alert.text : "" }
            Action { Layout.alignment: Qt.AlignHCenter; text: "OK"; primary: true; onClicked: win.alert = null }
        }
    }
}
