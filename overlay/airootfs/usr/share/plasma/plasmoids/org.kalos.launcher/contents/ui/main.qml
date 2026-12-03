// KalOS Launcher: search, pinned apps, all apps, and the power buttons.
// Its options are on the KalOS Settings "Launcher" page; right-click an app to pin or unpin it.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.coreaddons as CoreAddons
import org.kde.plasma.components as PC3
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.plasma.private.sessions

PlasmoidItem {
    id: root
    preferredRepresentation: compactRepresentation
    toolTipMainText: "KalOS"
    toolTipSubText: "Apps and search"

    readonly property color accent: "#7c6cff"
    readonly property color ink: "#eef0f8"
    readonly property color muted: "#959bb0"
    readonly property var cfg: Plasmoid.configuration

    property var apps: []
    property string query: ""
    property bool showAll: false
    property int current: 0  // chosen search result

    readonly property var byId: apps.reduce((map, a) => { map[a.id] = a; return map }, {})
    readonly property var pinned: cfg.pinned.map(id => byId[id]).filter(a => a !== undefined)
    readonly property var used: { try { return JSON.parse(cfg.used) } catch (e) { return {} } }
    readonly property var frequent: apps.filter(a => used[a.id] > 0 && cfg.pinned.indexOf(a.id) < 0)
        .sort((a, b) => used[b.id] - used[a.id]).slice(0, 4)
    readonly property var matches: {
        const wanted = query.trim().toLowerCase()
        if (!wanted) return []
        const starts = a => a.name.toLowerCase().startsWith(wanted) ? 0 : 1
        return apps.filter(a => a.words.includes(wanted)).sort((a, b) => starts(a) - starts(b)).slice(0, 12)
    }
    onQueryChanged: current = 0

    SessionManagement { id: session }
    CoreAddons.KUser { id: user }

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source.indexOf("apps.py list") >= 0 && data.stdout) {
                try { root.apps = JSON.parse(data.stdout) } catch (error) { console.warn(error) }
            }
        }
    }
    property int runs: 0
    function run(command) {
        runs += 1  // a unique comment makes the engine run the same command again
        shell.connectSource(command + " #" + runs)
    }
    function reload() { run("python /usr/lib/kalos/launcher/apps.py list") }
    function quoted(text) { return "'" + text.replace(/'/g, "'\\''") + "'" }

    function launch(app) {
        const counts = used
        counts[app.id] = (counts[app.id] || 0) + 1
        cfg.used = JSON.stringify(counts)
        run("python /usr/lib/kalos/launcher/apps.py launch " + quoted(app.id))
        expanded = false
    }
    function togglePin(id) {
        const list = cfg.pinned.slice()
        const at = list.indexOf(id)
        if (at < 0) list.push(id)
        else list.splice(at, 1)
        cfg.pinned = list
    }
    function openSettings(page) {
        run("python /usr/lib/kalos/settings/main.py " + page)
        expanded = false
    }

    onExpandedChanged: if (root.expanded) { query = ""; showAll = false; reload() }

    Plasmoid.contextualActions: [
        PlasmaCore.Action { text: "Launcher settings…"; icon.name: "configure"; onTriggered: root.openSettings("launcher") }
    ]
    Component.onCompleted: {
        const stock = Plasmoid.internalAction("configure")
        if (stock) stock.visible = false
        reload()
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: height
        Layout.preferredWidth: height
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.name: "KalOS launcher"
        Accessible.role: Accessible.Button
        Keys.onReturnPressed: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        property bool wasOpen: false
        onPressed: wasOpen = root.expanded
        onClicked: root.expanded = !wasOpen
        Rectangle {
            anchors { fill: parent; margins: 4 }
            radius: 10
            color: root.expanded ? "#2effffff" : parent.containsMouse ? "#18ffffff" : "transparent"
        }
        Image {
            anchors.centerIn: parent
            width: Math.round(parent.height * 0.62)
            height: width
            sourceSize: Qt.size(width * 2, height * 2)
            source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"
        }
    }

    component Words: Text {
        color: root.ink
        font.family: "Inter"
        font.pixelSize: 13
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component Chip: AbstractButton {
        id: chip
        implicitHeight: 28
        leftPadding: 12
        rightPadding: 12
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 14
            color: chip.hovered ? "#26ffffff" : "#14ffffff"
            border.color: chip.visualFocus ? "white" : "transparent"
        }
        contentItem: Words { text: chip.text; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
    }

    component PinMenu: Menu {
        id: menu
        property var app
        background: Rectangle { implicitWidth: 180; radius: 10; color: "#262839"; border.color: "#33ffffff" }
        MenuItem {
            id: item
            text: menu.app && root.cfg.pinned.indexOf(menu.app.id) >= 0 ? "Unpin" : "Pin to launcher"
            onTriggered: root.togglePin(menu.app.id)
            contentItem: Words { text: item.text; leftPadding: 6; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 8; color: item.highlighted ? Qt.alpha(root.accent, 0.35) : "transparent" }
        }
    }

    // An app as a tile (icon above name) or as a row (icon beside name)
    component AppButton: AbstractButton {
        id: button
        property var app
        property bool row: false
        property bool chosen: false
        Accessible.name: app ? app.name : ""
        Keys.onReturnPressed: clicked()
        onClicked: root.launch(app)
        background: Rectangle {
            radius: 12
            color: button.chosen ? Qt.alpha(root.accent, 0.28) : button.hovered ? "#16ffffff" : "transparent"
            border.color: button.visualFocus ? "white" : "transparent"
        }
        contentItem: Item {
            Kirigami.Icon {
                id: picture
                source: button.app ? button.app.icon : ""
                width: button.row ? 30 : 40
                height: width
                x: button.row ? 10 : (parent.width - width) / 2
                y: button.row ? (parent.height - height) / 2 : 10
            }
            Column {
                x: button.row ? 52 : 4
                y: button.row ? (parent.height - height) / 2 : picture.y + picture.height + 8
                width: parent.width - x - 6
                Words {
                    width: parent.width
                    text: button.app ? button.app.name : ""
                    font.pixelSize: button.row ? 13 : 11
                    horizontalAlignment: button.row ? Text.AlignLeft : Text.AlignHCenter
                }
                Words {
                    visible: button.row && text !== ""
                    width: parent.width
                    text: button.app ? button.app.about : ""
                    color: root.muted
                    font.pixelSize: 11
                }
            }
        }
        TapHandler {
            acceptedButtons: Qt.RightButton
            onTapped: pinMenu.popup()
        }
        PinMenu { id: pinMenu; app: button.app }
    }

    component Heading: Words {
        color: root.muted
        font.pixelSize: 11
        font.weight: Font.DemiBold
    }

    fullRepresentation: Item {
        id: panel
        readonly property int wide: [420, 480, 600][root.cfg.size]
        readonly property int tall: [440, 520, 640][root.cfg.size]  // the most it grows to
        readonly property int columns: [4, 5, 6][root.cfg.size]
        // Only as tall as what is in it. "All apps" is long, so it takes the full height.
        readonly property int fit: root.showAll && root.query.trim() === "" ? tall
            : Math.min(tall, Math.max(250, column.implicitHeight - scroller.implicitHeight + body.implicitHeight + 28))
        Layout.preferredWidth: wide
        Layout.minimumWidth: wide
        Layout.maximumWidth: wide
        Layout.preferredHeight: fit
        Layout.minimumHeight: fit
        Layout.maximumHeight: fit

        Connections {
            target: root
            function onExpandedChanged() {
                if (root.expanded) { search.clear(); search.forceActiveFocus(); scroller.contentY = 0 }
            }
        }
        Component.onCompleted: search.forceActiveFocus()

        ColumnLayout {
            id: column
            anchors { fill: parent; margins: 14 }
            spacing: 12

            TextField {
                id: search
                Layout.fillWidth: true
                implicitHeight: 40
                leftPadding: 40
                color: root.ink
                font.family: "Inter"
                font.pixelSize: 14
                placeholderText: "Search apps"
                placeholderTextColor: root.muted
                selectionColor: root.accent
                background: Rectangle { radius: 20; color: "#14ffffff"; border.color: search.activeFocus ? root.accent : "transparent" }
                onTextChanged: root.query = text
                onAccepted: if (root.matches.length > 0) root.launch(root.matches[root.current])
                Keys.onDownPressed: root.current = Math.min(root.matches.length - 1, root.current + 1)
                Keys.onUpPressed: root.current = Math.max(0, root.current - 1)
                Keys.onEscapePressed: { if (text !== "") clear(); else root.expanded = false }
                Kirigami.Icon {
                    x: 14
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    height: 16
                    source: "search-symbolic"
                    isMask: true
                    color: root.muted
                }
            }

            Flickable {
                id: scroller
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                contentWidth: width
                contentHeight: body.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                ColumnLayout {
                    id: body
                    width: scroller.width - 8
                    spacing: 6

                    // ---- search results
                    Repeater {
                        model: root.matches
                        delegate: AppButton {
                            required property var modelData
                            required property int index
                            app: modelData
                            row: true
                            chosen: index === root.current
                            Layout.fillWidth: true
                            implicitHeight: 46
                        }
                    }
                    Words {
                        visible: root.query.trim() !== "" && root.matches.length === 0
                        text: "No apps match"
                        color: root.muted
                        Layout.margins: 12
                    }

                    // ---- pinned
                    RowLayout {
                        visible: root.query.trim() === "" && !root.showAll
                        Heading { text: "PINNED"; Layout.fillWidth: true; Layout.leftMargin: 6 }
                        Chip { text: "All apps  ›"; onClicked: { root.showAll = true; scroller.contentY = 0 } }
                    }
                    Grid {
                        id: grid
                        visible: root.query.trim() === "" && !root.showAll
                        Layout.fillWidth: true
                        columns: panel.columns
                        Repeater {
                            model: root.pinned
                            delegate: AppButton {
                                required property var modelData
                                app: modelData
                                width: Math.floor(body.width / panel.columns)
                                height: 88
                            }
                        }
                    }
                    Words {
                        visible: root.query.trim() === "" && !root.showAll && root.pinned.length === 0
                        text: "Right-click an app in All apps to pin it here"
                        color: root.muted
                        Layout.margins: 12
                    }
                    Heading {
                        visible: root.query.trim() === "" && !root.showAll && root.cfg.showFrequent && root.frequent.length > 0
                        text: "USED OFTEN"
                        Layout.leftMargin: 6
                        Layout.topMargin: 10
                    }
                    Repeater {
                        model: root.query.trim() === "" && !root.showAll && root.cfg.showFrequent ? root.frequent : []
                        delegate: AppButton {
                            required property var modelData
                            app: modelData
                            row: true
                            Layout.fillWidth: true
                            implicitHeight: 46
                        }
                    }

                    // ---- all apps
                    RowLayout {
                        visible: root.query.trim() === "" && root.showAll
                        Heading { text: "ALL APPS"; Layout.fillWidth: true; Layout.leftMargin: 6 }
                        Chip { text: "‹  Back"; onClicked: { root.showAll = false; scroller.contentY = 0 } }
                    }
                    Grid {
                        visible: root.query.trim() === "" && root.showAll && root.cfg.allView === "grid"
                        Layout.fillWidth: true
                        columns: panel.columns
                        Repeater {
                            model: root.showAll && root.cfg.allView === "grid" ? root.apps : []
                            delegate: AppButton {
                                required property var modelData
                                app: modelData
                                width: Math.floor(body.width / panel.columns)
                                height: 88
                            }
                        }
                    }
                    Repeater {
                        model: root.query.trim() === "" && root.showAll && root.cfg.allView !== "grid" ? root.apps : []
                        delegate: ColumnLayout {
                            id: line
                            required property var modelData
                            required property int index
                            readonly property string letter: modelData.name.charAt(0).toUpperCase()
                            Layout.fillWidth: true
                            spacing: 2
                            Heading {
                                visible: line.index === 0 || root.apps[line.index - 1].name.charAt(0).toUpperCase() !== line.letter
                                text: line.letter
                                color: root.accent
                                Layout.leftMargin: 14
                                Layout.topMargin: 8
                            }
                            AppButton { app: line.modelData; row: true; Layout.fillWidth: true; implicitHeight: 46 }
                        }
                    }
                }
            }

            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#1effffff" }

            RowLayout {
                spacing: 8
                Rectangle {
                    width: 30
                    height: 30
                    radius: 15
                    color: root.accent
                    Words { anchors.centerIn: parent; text: (user.fullName || user.loginName).charAt(0).toUpperCase(); font.weight: Font.DemiBold }
                }
                Words { text: user.fullName || user.loginName; Layout.fillWidth: true }

                component Round: AbstractButton {
                    id: round
                    property string symbol
                    property string tip
                    implicitWidth: 32
                    implicitHeight: 32
                    Accessible.name: tip
                    PC3.ToolTip.visible: hovered
                    PC3.ToolTip.delay: 600
                    PC3.ToolTip.text: tip
                    Keys.onReturnPressed: clicked()
                    background: Rectangle {
                        radius: 16
                        color: round.hovered ? "#26ffffff" : "#10ffffff"
                        border.color: round.visualFocus ? "white" : "transparent"
                    }
                    contentItem: Item {
                        Kirigami.Icon { anchors.centerIn: parent; width: 16; height: 16; source: round.symbol; isMask: true; color: root.ink }
                    }
                }
                Round { symbol: "settings-configure-symbolic"; tip: "Launcher settings"; onClicked: root.openSettings("launcher") }
                Round { visible: root.cfg.showPower; symbol: "system-lock-screen-symbolic"; tip: "Lock"; onClicked: { root.expanded = false; session.lock() } }
                Round { visible: root.cfg.showPower; symbol: "system-log-out-symbolic"; tip: "Sign out"; onClicked: { root.expanded = false; session.requestLogout() } }
                Round { visible: root.cfg.showPower; symbol: "system-reboot-symbolic"; tip: "Restart"; onClicked: { root.expanded = false; session.requestReboot() } }
                Round { visible: root.cfg.showPower; symbol: "system-shutdown-symbolic"; tip: "Shut down"; onClicked: { root.expanded = false; session.requestShutdown() } }
            }
        }
    }
}
