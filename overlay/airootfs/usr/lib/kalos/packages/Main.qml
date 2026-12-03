// KalOS Packages, laid out like a store: For you, Categories, an app page, Installed and Updates.
// "pkg" is main.py.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1040
    height: 700
    minimumWidth: 800
    minimumHeight: 520
    visible: true
    title: "KalOS Packages"
    color: "#15161f"
    font.family: "Inter"
    font.pixelSize: 13

    readonly property color accent: "#7c6cff"
    readonly property color ink: "#eef0f8"
    readonly property color muted: "#959bb0"
    readonly property color surface: "#1e2030"
    readonly property var badges: ({arch: {name: "Arch", tint: "#1793d1"}, aur: {name: "AUR", tint: "#d9822b"},
                                    flathub: {name: "Flathub", tint: "#2fa66a"}})
    readonly property bool onApp: pkg.app.name !== undefined
    property bool showLog: false
    property var asking: null  // a change waiting for "yes"
    property string script: ""
    property bool scriptLoading: false
    property bool readIt: false

    function request(action, item) {
        if (item.source === "aur" && (action === "install" || action === "update")) {
            asking = {action: action, item: item}
            script = ""
            readIt = false
            scriptLoading = true
            pkg.readScript(item.name)
        } else if (action === "remove") {
            asking = {action: action, item: item}
        } else {
            pkg.run(action, item.source, item.name, item.extra)
        }
    }
    function go() {
        const a = asking
        asking = null
        pkg.run(a.action, a.item.source, a.item.name, a.item.extra)
    }
    function categoryTitle() {
        const c = pkg.categories.find(c => c.key === pkg.category)
        return c ? c.title : ""
    }

    Connections {
        target: pkg
        function onScriptReady(name, text) {
            if (win.asking && win.asking.item.name === name) {
                win.script = text
                win.scriptLoading = false
            }
        }
    }
    Shortcut { sequence: "Ctrl+F"; onActivated: field.forceActiveFocus() }
    Shortcut { sequence: "Escape"; enabled: win.onApp && win.asking === null; onActivated: pkg.closeApp() }
    // the window stays until a change has finished: stopping pacman half way can break the system
    onClosing: close => { if (pkg.busy !== "") { close.accepted = false; win.showLog = true } }

    // ------------------------------------------------------------------ building blocks

    component Words: Text {
        color: win.ink
        font.family: "Inter"
        font.pixelSize: 13
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component Action: AbstractButton {
        id: action
        property bool primary: false
        property bool danger: false
        implicitHeight: 34
        leftPadding: 18
        rightPadding: 18
        opacity: enabled ? 1 : 0.45
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: height / 2
            color: action.primary ? (action.hovered ? "#9184ff" : win.accent)
                 : action.danger && action.hovered ? "#66e5484d" : action.hovered ? "#26ffffff" : "#16ffffff"
            border.width: action.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: Words { text: action.text; font.pixelSize: 12; font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
    }

    // The app's picture, or its first letter when there is none
    component Picture: Item {
        id: picture
        property var app
        property int size: 56
        readonly property string name: app && app.title ? app.title : ""
        implicitWidth: size
        implicitHeight: size
        Rectangle {
            anchors.fill: parent
            visible: art.status !== Image.Ready
            radius: picture.size * 0.24
            readonly property var colours: ["#7c6cff", "#2563eb", "#0f9d8a", "#d9468f", "#d9731a", "#64748b"]
            color: colours[picture.name ? picture.name.charCodeAt(0) % colours.length : 0]
            Words {
                anchors.centerIn: parent
                text: picture.name.charAt(0).toUpperCase()
                font.pixelSize: picture.size * 0.45
                font.weight: Font.DemiBold
            }
        }
        Image {
            id: art
            anchors.fill: parent
            source: picture.app && picture.app.icon ? picture.app.icon : ""
            sourceSize: Qt.size(picture.size * 2, picture.size * 2)
            fillMode: Image.PreserveAspectFit
            asynchronous: true
        }
    }

    component Badge: Rectangle {
        id: badge
        property string source: "arch"
        readonly property var kind: win.badges[source] || win.badges.arch
        implicitWidth: label.implicitWidth + 14
        implicitHeight: 17
        radius: 8
        color: Qt.alpha(kind.tint, 0.25)
        Words { id: label; anchors.centerIn: parent; text: badge.kind.name; font.pixelSize: 9; font.weight: Font.DemiBold }
    }

    // A square card, as in a store's rows
    component AppCard: AbstractButton {
        id: card
        property var app
        implicitWidth: 138
        implicitHeight: 168
        Accessible.name: app ? app.title : ""
        onClicked: pkg.openApp(app)
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 18
            color: card.hovered ? "#272a3d" : win.surface
            border.color: card.visualFocus ? "white" : "transparent"
        }
        contentItem: Item {
            Picture { id: art; app: card.app; size: 64; anchors.horizontalCenter: parent.horizontalCenter; y: 14 }
            Column {
                anchors { left: parent.left; right: parent.right; top: art.bottom; margins: 10; topMargin: 12 }
                spacing: 5
                Words { width: parent.width; text: card.app ? card.app.title : ""; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 6
                    Badge { source: card.app ? card.app.source : "arch" }
                    Words { visible: card.app !== undefined && card.app.installed === true; text: "✓"; color: "#34d399"; font.pixelSize: 11 }
                }
            }
        }
    }

    // One line of a list: picture, name, button
    component AppRow: AbstractButton {
        id: line
        property var app
        implicitHeight: 72
        Accessible.name: app ? app.title : ""
        onClicked: pkg.openApp(app)
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 16
            color: line.hovered ? "#272a3d" : win.surface
            border.color: line.visualFocus ? "white" : "transparent"
        }
        contentItem: RowLayout {
            spacing: 14
            Picture { app: line.app; size: 46; Layout.leftMargin: 14 }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                RowLayout {
                    spacing: 8
                    Words { text: line.app ? line.app.title : ""; font.weight: Font.DemiBold; font.pixelSize: 14; Layout.maximumWidth: 300 }
                    Badge { source: line.app ? line.app.source : "arch" }
                    Words { text: line.app ? line.app.version : ""; color: win.muted; font.pixelSize: 11; Layout.maximumWidth: 140 }
                    Words { text: line.app && line.app.popularity ? line.app.popularity : ""; color: "#b9aeff"; font.pixelSize: 11; Layout.fillWidth: true }
                }
                Words { text: line.app ? (line.app.about || line.app.name) : ""; color: win.muted; font.pixelSize: 12; Layout.fillWidth: true }
            }
            Action {
                Layout.rightMargin: 12
                visible: line.app !== undefined && (pkg.page === "updates" || !line.app.installed)
                text: pkg.page === "updates" ? "Update" : "Install"
                primary: true
                enabled: pkg.busy === "" && (line.app === undefined || line.app.source !== "aur" || pkg.yayInstalled)
                onClicked: win.request(pkg.page === "updates" ? "update" : "install", line.app)
            }
            Words {
                Layout.rightMargin: 16
                visible: line.app !== undefined && line.app.installed === true && pkg.page !== "updates"
                text: "✓ Installed"
                color: "#34d399"
                font.pixelSize: 11
            }
        }
    }

    component Scroller: Flickable {
        default property alias content: body.data
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        contentWidth: width
        contentHeight: body.implicitHeight + 8
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        ColumnLayout { id: body; width: parent.width - 10; spacing: 14 }
    }

    // ------------------------------------------------------------------ window

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 190
            color: "#1b1d2a"
            ColumnLayout {
                anchors { fill: parent; margins: 12 }
                spacing: 3
                Words { text: "Packages"; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.margins: 8 }
                Repeater {
                    model: [{id: "home", name: "For you"}, {id: "categories", name: "Categories"},
                            {id: "installed", name: "Installed"}, {id: "updates", name: "Updates"}, {id: "settings", name: "Settings"}]
                    delegate: AbstractButton {
                        id: nav
                        required property var modelData
                        readonly property bool chosen: pkg.page === modelData.id || pkg.page === "category" && modelData.id === "categories"
                        Layout.fillWidth: true
                        implicitHeight: 40
                        Accessible.name: modelData.name
                        onClicked: { field.clear(); pkg.open(modelData.id) }
                        Keys.onReturnPressed: clicked()
                        background: Rectangle {
                            radius: 20
                            color: nav.chosen ? Qt.alpha(win.accent, 0.25) : nav.hovered ? "#10ffffff" : "transparent"
                            border.width: nav.visualFocus ? 2 : 0
                            border.color: "white"
                        }
                        contentItem: Words { leftPadding: 14; text: nav.modelData.name; verticalAlignment: Text.AlignVCenter }
                    }
                }
                Item { Layout.fillHeight: true }
                Words {
                    Layout.fillWidth: true
                    Layout.margins: 8
                    wrapMode: Text.Wrap
                    color: win.muted
                    font.pixelSize: 11
                    text: pkg.snapshot ? "Arch packages are from the " + pkg.snapshot + " snapshot and update together with KalOS." : ""
                }
                Action {
                    Layout.fillWidth: true
                    text: "Refresh lists"
                    enabled: pkg.busy === ""
                    onClicked: pkg.run("refresh", "", "", "")
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 18
            spacing: 14

            TextField {
                id: field
                Layout.fillWidth: true
                implicitHeight: 44
                leftPadding: 44
                color: win.ink
                font.pixelSize: 14
                placeholderText: pkg.page === "category" ? "Search in " + win.categoryTitle() : "Search apps and packages"
                placeholderTextColor: win.muted
                selectionColor: win.accent
                onAccepted: pkg.page === "category" ? pkg.filterCategory(text) : pkg.search(text)
                background: Rectangle {
                    radius: 22; color: "#14ffffff"; border.color: field.activeFocus ? win.accent : "transparent"
                    // a magnifying glass
                    Rectangle { x: 17; y: 14; width: 13; height: 13; radius: 7; color: "transparent"; border.width: 2; border.color: win.muted }
                    Rectangle { x: 27; y: 27; width: 7; height: 2; radius: 1; rotation: 45; color: win.muted }
                }
            }

            // title, and the source chips where they mean something
            RowLayout {
                visible: !win.onApp && pkg.page !== "home"
                spacing: 6
                Action { visible: pkg.page === "category"; text: "‹"; onClicked: pkg.open("categories") }
                Words {
                    text: pkg.page === "category" ? win.categoryTitle() + (pkg.total ? "  ·  " + pkg.total : "") : pkg.page === "categories" ? "Categories"
                        : pkg.page === "installed" ? "Installed" : pkg.page === "updates" ? "Updates" : pkg.page === "settings" ? "Settings"
                        : "Results for “" + pkg.query + "”"
                    font.pixelSize: 22
                    font.weight: Font.DemiBold
                    Layout.maximumWidth: 380
                    Layout.rightMargin: 12
                }
                Item { Layout.fillWidth: true }
                Repeater {
                    model: ["search", "installed", "updates"].includes(pkg.page)
                        ? [{id: "all", name: "All"}, {id: "arch", name: "Arch"}, {id: "aur", name: "AUR"}, {id: "flathub", name: "Flathub"}]
                        : pkg.page === "category" ? [{id: "all", name: "All"}, {id: "arch", name: "Arch"}, {id: "aur", name: "AUR"}] : []
                    delegate: Action {
                        required property var modelData
                        text: modelData.name
                        primary: pkg.source === modelData.id
                        onClicked: pkg.setSource(modelData.id)
                    }
                }
            }

            Rectangle {
                visible: !pkg.flathubReady && pkg.flatpakInstalled && !win.onApp
                Layout.fillWidth: true
                implicitHeight: 46
                radius: 23
                color: win.surface
                RowLayout {
                    anchors { fill: parent; leftMargin: 18; rightMargin: 6 }
                    Words { Layout.fillWidth: true; text: "Switch on Flathub to get its apps too."; color: win.muted }
                    Action { text: "Switch on"; enabled: pkg.busy === ""; onClicked: pkg.run("enable-flathub", "", "", "") }
                }
            }
            Words { visible: pkg.problems !== "" && !win.onApp; Layout.fillWidth: true; wrapMode: Text.Wrap; text: pkg.problems; color: "#ffd479" }

            // ---------------- sort and filter
            Flow {
                visible: !win.onApp && ["category", "search", "installed"].includes(pkg.page)
                Layout.fillWidth: true
                spacing: 6
                ComboBox {
                    id: sorter
                    implicitWidth: 190
                    implicitHeight: 34
                    textRole: "name"
                    model: [{id: "installs", name: "Sort: Most installed"}, {id: "votes", name: "Sort: Most voted (AUR)"},
                            {id: "name", name: "Sort: Name A to Z"}]
                    currentIndex: ["installs", "votes", "name"].indexOf(pkg.sortBy)
                    onActivated: index => pkg.setSort(model[index].id)
                    font.pixelSize: 12
                    palette.buttonText: win.ink
                    palette.button: "#2a2d40"
                    palette.window: "#23253a"
                    palette.base: "#23253a"
                    palette.text: win.ink
                    palette.windowText: win.ink
                    palette.highlight: win.accent
                    palette.highlightedText: "white"
                    palette.dark: win.ink
                    palette.mid: "#2a2d40"
                    palette.light: "#34374d"
                    palette.midlight: "#34374d"
                    background: Rectangle { radius: 17; color: "#1affffff"; border.color: sorter.visualFocus ? win.accent : "transparent" }
                }
                Repeater {
                    model: pkg.page === "installed" ? [] : [{id: "all", name: "Everything"}, {id: "new", name: "Not installed"}, {id: "installed", name: "Installed"}]
                    delegate: Action {
                        required property var modelData
                        text: modelData.name
                        primary: pkg.showKind === modelData.id
                        onClicked: pkg.setShow(modelData.id)
                    }
                }
                Action {
                    text: (pkg.hideStale ? "✓ " : "") + "Hide unmaintained"
                    primary: pkg.hideStale
                    onClicked: pkg.setHideStale(!pkg.hideStale)
                }
            }

            Words {
                visible: !win.onApp && ["home", "categories", "category"].includes(pkg.page) && (pkg.cataloguing || pkg.note !== "")
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: pkg.cataloguing ? win.muted : "#ffd479"
                text: pkg.cataloguing ? "Loading every app from Arch and the AUR… (the first time takes a while)" : pkg.note
            }

            // ---------------- Settings
            Scroller {
                visible: !win.onApp && pkg.page === "settings"
                Repeater {
                    model: [
                        {key: "units", title: "Show sizes in", about: "1 MB is 1000 × 1000 bytes. 1 MiB is 1024 × 1024 bytes.",
                         options: [{v: "MB", n: "MB"}, {v: "MiB", n: "MiB"}, {v: "both", n: "Both"}]},
                        {key: "sort", title: "Sort apps by", about: "What you see first in a category or search.",
                         options: [{v: "installs", n: "Most installed"}, {v: "votes", n: "Most voted"}, {v: "name", n: "Name"}]},
                        {key: "hideStale", title: "Hide unmaintained AUR packages", about: "Orphaned, or flagged as out of date.",
                         options: [{v: false, n: "Show"}, {v: true, n: "Hide"}]},
                        {key: "popularity", title: "Show how many PCs have each app", about: "From Arch’s opt-in survey, pkgstats.",
                         options: [{v: true, n: "Show"}, {v: false, n: "Hide"}]}
                    ]
                    delegate: Rectangle {
                        id: setting
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: settingBody.implicitHeight + 28
                        radius: 18
                        color: win.surface
                        ColumnLayout {
                            id: settingBody
                            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                            spacing: 6
                            Words { text: setting.modelData.title; font.weight: Font.DemiBold }
                            Words { text: setting.modelData.about; color: win.muted; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            RowLayout {
                                spacing: 6
                                Repeater {
                                    model: setting.modelData.options
                                    delegate: Action {
                                        required property var modelData
                                        text: modelData.n
                                        primary: pkg.settings[setting.modelData.key] === modelData.v
                                        onClicked: pkg.setSetting(setting.modelData.key, modelData.v)
                                    }
                                }
                            }
                        }
                    }
                }
                RowLayout {
                    spacing: 8
                    Action { text: "Refresh package lists"; enabled: pkg.busy === ""; onClicked: pkg.run("refresh", "", "", "") }
                    Action { text: "Fetch AUR list again"; enabled: !pkg.cataloguing; onClicked: pkg.clearCache() }
                    Action { visible: !pkg.flathubReady && pkg.flatpakInstalled; text: "Switch Flathub on"; enabled: pkg.busy === ""; onClicked: pkg.run("enable-flathub", "", "", "") }
                }
            }

            // ---------------- For you
            Scroller {
                visible: !win.onApp && pkg.page === "home"
                Repeater {
                    model: pkg.page === "home" ? pkg.home : []
                    delegate: ColumnLayout {
                        id: shelf
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 10
                        RowLayout {
                            Words { text: shelf.modelData.title; font.pixelSize: 18; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Words { visible: shelf.modelData.total > 0; text: shelf.modelData.total + " apps"; color: win.muted; font.pixelSize: 11 }
                            Action { visible: shelf.modelData.key !== ""; text: "See all  ›"; onClicked: pkg.openCategory(shelf.modelData.key) }
                        }
                        ListView {
                            Layout.fillWidth: true
                            Layout.preferredHeight: shelf.modelData.featured ? 150 : 168
                            orientation: ListView.Horizontal
                            clip: true
                            spacing: 12
                            boundsBehavior: Flickable.StopAtBounds
                            model: shelf.modelData.apps
                            delegate: Loader {
                                id: slot
                                required property var modelData
                                sourceComponent: shelf.modelData.featured ? banner : square
                                Component { id: square; AppCard { app: slot.modelData } }
                                Component {
                                    id: banner
                                    AbstractButton {
                                        id: hero
                                        implicitWidth: 300
                                        implicitHeight: 150
                                        Accessible.name: slot.modelData.title
                                        onClicked: pkg.openApp(slot.modelData)
                                        Keys.onReturnPressed: clicked()
                                        background: Rectangle {
                                            radius: 22
                                            border.color: hero.visualFocus ? "white" : hero.hovered ? win.accent : "transparent"
                                            gradient: Gradient {
                                                orientation: Gradient.Horizontal
                                                GradientStop { position: 0; color: "#3a2f8f" }
                                                GradientStop { position: 1; color: "#1f4f7a" }
                                            }
                                        }
                                        contentItem: RowLayout {
                                            spacing: 16
                                            Picture { app: slot.modelData; size: 76; Layout.leftMargin: 20 }
                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                Layout.rightMargin: 14
                                                spacing: 4
                                                Words { text: slot.modelData.categoryName.toUpperCase(); color: "#c9c3ff"; font.pixelSize: 10; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                                Words { text: slot.modelData.title; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                                Words { text: slot.modelData.about; color: "#d5d8ee"; font.pixelSize: 11; wrapMode: Text.Wrap; maximumLineCount: 2; Layout.fillWidth: true }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ---------------- Categories
            Scroller {
                visible: !win.onApp && pkg.page === "categories"
                GridLayout {
                    Layout.fillWidth: true
                    columns: win.width > 920 ? 3 : 2
                    columnSpacing: 12
                    rowSpacing: 12
                    Repeater {
                        model: pkg.categories
                        delegate: AbstractButton {
                            id: kind
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 104
                            Accessible.name: modelData.title
                            onClicked: pkg.openCategory(modelData.key)
                            Keys.onReturnPressed: clicked()
                            background: Rectangle {
                                radius: 20
                                color: Qt.alpha(kind.modelData.tint, kind.hovered ? 0.45 : 0.28)
                                border.color: kind.visualFocus ? "white" : Qt.alpha(kind.modelData.tint, 0.8)
                            }
                            contentItem: RowLayout {
                                spacing: 14
                                Picture { app: ({icon: kind.modelData.icon, title: kind.modelData.title}); size: 50; Layout.leftMargin: 18 }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Words { text: kind.modelData.title; font.pixelSize: 14; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.rightMargin: 8 }
                                    Words { text: kind.modelData.count + " apps"; color: win.muted; font.pixelSize: 11 }
                                }
                            }
                        }
                    }
                }
            }

            // ---------------- one category, search results, installed, updates
            ListView {
                id: list
                visible: !win.onApp && ["category", "search", "installed", "updates"].includes(pkg.page)
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 8
                model: pkg.results
                boundsBehavior: Flickable.StopAtBounds
                // adding a page replaces the model, so the place in the list is kept by hand
                property real kept: 0
                onModelChanged: if (pkg.page === "category" && kept > 0) Qt.callLater(() => contentY = originY + kept)
                onContentYChanged: if (pkg.page === "category" && count > 0 && !pkg.loading) {
                    if (atYEnd && count < pkg.total) { kept = contentY - originY; pkg.more() }
                    else if (contentY - originY < 5) kept = 0
                }
                ScrollBar.vertical: ScrollBar {}
                delegate: AppRow {
                    required property var modelData
                    app: modelData
                    width: ListView.view.width - 10
                }
                footer: Item {
                    width: ListView.view.width
                    height: pkg.page === "category" && list.count > 0 && list.count < pkg.total ? 46 : 0
                    visible: height > 0
                    Action { anchors.centerIn: parent; text: pkg.loading ? "Loading…" : "Show more"; enabled: !pkg.loading
                        onClicked: { list.kept = list.contentY - list.originY; pkg.more() } }
                }
                Column {
                    anchors.centerIn: parent
                    spacing: 10
                    visible: (pkg.loading && list.count === 0) || (!pkg.loading && list.count === 0)
                    BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: pkg.loading; visible: running }
                    Words {
                        anchors.horizontalCenter: parent.horizontalCenter
                        color: win.muted
                        text: pkg.loading ? (pkg.page === "updates" ? "Checking for updates…"
                               : "Looking…")
                            : pkg.page === "search" ? "Nothing found" : pkg.page === "updates" ? "AUR and Flathub apps are up to date" : "Nothing here"
                    }
                }
            }

            // ---------------- an app's page
            Scroller {
                visible: win.onApp
                Action { text: "‹  Back"; onClicked: pkg.closeApp() }
                RowLayout {
                    spacing: 22
                    Picture { app: pkg.app; size: 112 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Words { text: pkg.app.title || ""; font.pixelSize: 28; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        RowLayout {
                            spacing: 8
                            Badge { source: pkg.app.source || "arch" }
                            Words { text: pkg.app.categoryName || pkg.app.name || ""; color: win.muted }
                        }
                        RowLayout {
                            Layout.topMargin: 8
                            spacing: 8
                            Action {
                                visible: !pkg.app.installed
                                text: "Install"
                                primary: true
                                implicitWidth: 140
                                enabled: pkg.busy === "" && (pkg.app.source !== "aur" || pkg.yayInstalled)
                                onClicked: win.request("install", pkg.app)
                            }
                            Action {
                                visible: pkg.app.installed === true && !!pkg.app.desktop
                                text: "Open"
                                primary: true
                                implicitWidth: 120
                                onClicked: pkg.launch(pkg.app.desktop)
                            }
                            Action {
                                visible: pkg.app.installed === true
                                text: pkg.app.protected ? "Part of KalOS" : "Remove"
                                danger: true
                                enabled: pkg.busy === "" && !pkg.app.protected
                                onClicked: win.request("remove", pkg.app)
                            }
                        }
                        Words {
                            visible: pkg.app.source === "aur"
                            text: pkg.yayInstalled ? "From the AUR: made by volunteers. You can read the build script before it runs."
                                                   : "AUR apps need yay, which this system does not have yet."
                            color: "#ffd479"
                            font.pixelSize: 11
                            wrapMode: Text.Wrap
                            Layout.fillWidth: true
                        }
                    }
                }
                Words { text: pkg.app.about || ""; wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 14 }
                Words { text: "About this app"; font.pixelSize: 16; font.weight: Font.DemiBold }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: facts.implicitHeight + 28
                    radius: 18
                    color: win.surface
                    ColumnLayout {
                        id: facts
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                        spacing: 9
                        Words { visible: pkg.details.length === 0; text: "Loading…"; color: win.muted }
                        Repeater {
                            model: pkg.details
                            delegate: RowLayout {
                                required property var modelData
                                spacing: 16
                                Words { text: modelData.name; color: win.muted; Layout.preferredWidth: 120; Layout.alignment: Qt.AlignTop }
                                Words { text: modelData.value; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
                            }
                        }
                    }
                }
            }

            // ---------------- the change being made
            Rectangle {
                visible: pkg.busy !== "" || pkg.outcome !== ""
                Layout.fillWidth: true
                implicitHeight: progressColumn.implicitHeight + 24 + (win.showLog ? 180 : 0)
                radius: 18
                color: "#262a42"
                border.color: pkg.failed ? "#e5484d" : win.accent
                ColumnLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 12; topMargin: 12; bottomMargin: 12 }
                    spacing: 8
                    ColumnLayout {
                        id: progressColumn
                        Layout.fillWidth: true
                        spacing: 9
                        RowLayout {
                            spacing: 10
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Words { Layout.fillWidth: true; text: pkg.busy !== "" ? pkg.busy : pkg.outcome; color: pkg.failed ? "#ff8a8e" : win.ink; font.weight: Font.DemiBold }
                                Words { visible: pkg.busy !== ""; Layout.fillWidth: true; text: pkg.stage; color: win.muted; font.pixelSize: 11 }
                            }
                            Words { visible: pkg.busy !== ""; text: pkg.percent + "%"; color: "#b9aeff"; font.pixelSize: 20; font.weight: Font.DemiBold }
                            Action { visible: pkg.log !== ""; text: win.showLog ? "Hide details" : "Details"; onClicked: win.showLog = !win.showLog }
                            Action { visible: pkg.busy === ""; text: "Close"; onClicked: { win.showLog = false; pkg.dismissOutcome() } }
                        }
                        Rectangle {
                            id: track
                            visible: pkg.busy !== ""
                            Layout.fillWidth: true
                            implicitHeight: 10
                            radius: 5
                            color: "#33ffffff"
                            clip: true
                            Accessible.role: Accessible.ProgressBar
                            Rectangle {
                                height: parent.height
                                radius: 5
                                width: Math.max(height, parent.width * pkg.percent / 100)
                                color: win.accent
                                Behavior on width { NumberAnimation { duration: 300 } }
                            }
                            // a light that keeps moving through the long silent stretches
                            Rectangle {
                                width: 80; height: parent.height; radius: 5
                                color: "#40ffffff"
                                SequentialAnimation on x {
                                    running: pkg.busy !== ""
                                    loops: Animation.Infinite
                                    NumberAnimation { from: -80; to: track.width; duration: 1500 }
                                }
                            }
                        }
                    }
                    ScrollView {
                        visible: win.showLog
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        TextArea {
                            readOnly: true
                            text: pkg.log
                            textFormat: TextEdit.PlainText
                            color: win.muted
                            font.family: "monospace"
                            font.pixelSize: 11
                            wrapMode: TextEdit.WrapAnywhere
                            background: null
                            onTextChanged: cursorPosition = length
                        }
                    }
                }
            }
        }
    }

    // ---------------- something went wrong
    Popup {
        anchors.centerIn: Overlay.overlay
        visible: !!pkg.error.title
        modal: true
        width: 440
        padding: 24
        closePolicy: Popup.CloseOnEscape
        onClosed: pkg.dismissError()
        background: Rectangle { radius: 22; color: win.surface; border.color: "#e5484d" }
        contentItem: ColumnLayout {
            spacing: 12
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                width: 56; height: 56; radius: 28
                color: "#e5484d"
                Words { anchors.centerIn: parent; text: "!"; font.pixelSize: 30; font.weight: Font.Bold }
            }
            Words { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: pkg.error.title || ""; font.pixelSize: 18; font.weight: Font.DemiBold }
            Words { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: pkg.error.text || "" }
            Words {
                visible: !!pkg.error.why
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                maximumLineCount: 4
                text: pkg.error.why || ""
                color: win.muted
                font.family: "monospace"
                font.pixelSize: 11
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 8
                Action { text: "Close"; onClicked: pkg.dismissError() }
                Action { visible: pkg.log !== ""; text: "Show details"; onClicked: { win.showLog = true; pkg.dismissError() } }
                Action { visible: !!pkg.error.retry; text: "Try again"; primary: true; onClicked: pkg.retry() }
            }
        }
    }

    // ---------------- confirm removing, and read AUR build scripts first
    Popup {
        anchors.centerIn: Overlay.overlay
        visible: win.asking !== null
        modal: true
        width: ask.building ? 680 : 420
        padding: 20
        closePolicy: Popup.CloseOnEscape
        onClosed: win.asking = null
        background: Rectangle { radius: 22; color: win.surface; border.color: "#33ffffff" }
        contentItem: ColumnLayout {
            id: ask
            readonly property bool building: win.asking !== null && win.asking.item.source === "aur" && win.asking.action !== "remove"
            spacing: 12
            Words {
                text: win.asking ? (win.asking.action === "remove" ? "Remove " : win.asking.action === "update" ? "Update " : "Install ") + win.asking.item.title + "?" : ""
                font.pixelSize: 17
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            Words {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: win.muted
                text: ask.building ? "AUR packages are made by volunteers. This script runs on your computer to build the app. Read it, especially where it downloads from."
                    : "It is removed together with anything only it needed."
            }
            ScrollView {
                visible: ask.building
                Layout.fillWidth: true
                Layout.preferredHeight: 300
                background: Rectangle { radius: 10; color: "#101120" }
                TextArea {
                    readOnly: true
                    text: win.scriptLoading ? "Fetching the build script…" : win.script || "The build script could not be fetched."
                    textFormat: TextEdit.PlainText
                    color: "#c9cde0"
                    font.family: "monospace"
                    font.pixelSize: 11
                    background: null
                }
            }
            CheckBox {
                visible: ask.building
                checked: win.readIt
                onToggled: win.readIt = checked
                palette.windowText: win.ink
                text: "I have looked at the script and want to run it"
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                Action { text: "Cancel"; onClicked: win.asking = null }
                Action {
                    text: win.asking && win.asking.action === "remove" ? "Remove" : "Continue"
                    primary: true
                    enabled: !ask.building || (win.readIt && win.script !== "")
                    onClicked: win.go()
                }
            }
        }
    }
}
