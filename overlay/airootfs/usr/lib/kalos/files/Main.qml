import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: fs.windowSize.width
    height: fs.windowSize.height
    minimumWidth: 620
    minimumHeight: 400
    visible: true
    title: "KalOS Files"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    font.family: "Inter"
    font.pixelSize: 13

    readonly property color accent: fs.options.accent
    readonly property color ink: "#eef0f4"
    readonly property color dim: "#8b90a0"
    readonly property color hover: "#14ffffff"
    readonly property bool maxed: visibility === Window.Maximized
    property string selected: ""
    property var menuEntry: null
    property string adminStatus: ""
    readonly property bool listView: fs.options.view === "list"
    readonly property int iconSize: fs.options.iconSize

    onClosing: if (visibility === Window.Windowed) fs.saveWindowSize(width, height)

    function toggleMax() { maxed ? showNormal() : showMaximized() }
    function trash(path) {
        if (!fs.options.confirmTrash) { fs.trash(path); return }
        confirm.path = path
        confirm.open()
    }
    function ask(title, text, action) {
        namer.heading = title
        namer.action = action
        field.text = text
        namer.open()
    }

    // Opening another folder resets the search and selection (a refresh doesn't).
    readonly property string shownPath: fs.path
    onShownPathChanged: { search.clear(); selected = "" }

    Connections {
        target: fs
        function onFailed(message) { toast.text = message; toast.visible = true; toastTimer.restart() }
        function onAdminResult(message) { win.adminStatus = message }
    }

    Shortcut { sequences: [StandardKey.Back]; onActivated: fs.back() }
    Shortcut { sequences: [StandardKey.Forward]; onActivated: fs.forward() }
    Shortcut { sequence: "Alt+Up"; onActivated: fs.up() }
    Shortcut { sequence: "Ctrl+H"; onActivated: fs.toggleHidden() }
    Shortcut { sequence: "Ctrl+F"; onActivated: search.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: win.ask("New folder", "", n => fs.newFolder(n)) }
    Shortcut {
        sequence: "F2"
        enabled: win.selected !== ""
        onActivated: { const p = win.selected; win.ask("Rename", p.split("/").pop(), n => fs.rename(p, n)) }
    }
    Shortcut { sequence: "Delete"; enabled: win.selected !== "" && !search.activeFocus; onActivated: win.trash(win.selected) }
    Shortcut { sequence: "Ctrl+,"; onActivated: settings.open() }

    component RoundButton2: AbstractButton {
        id: btn
        property string symbol
        property color glow: win.hover
        implicitWidth: 34
        implicitHeight: 34
        opacity: enabled ? 1 : 0.3
        background: Rectangle { radius: 10; color: btn.hovered ? btn.glow : "transparent" }
        contentItem: Text {
            text: btn.symbol; color: win.ink; font.pixelSize: 17
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
    }

    component WinButton: AbstractButton {
        id: wb
        property string kind  // minimize | maximize | restore | close
        implicitWidth: 28
        implicitHeight: 28
        background: Rectangle {
            radius: 9
            color: !wb.hovered ? "transparent" : wb.kind === "close" ? "#e5484d" : "#737c6cff"
        }
        contentItem: Image { source: "file:///usr/share/aurorae/themes/KalOS/" + wb.kind + ".svg"; sourceClipRect: Qt.rect(0, 0, 28, 28) }
    }

    Rectangle {
        id: frame
        anchors.fill: parent
        radius: win.maxed ? 0 : 18
        color: fs.options.solid ? "#ff121420" : "#f2121420"
        border.color: "#26ffffff"

        // Sidebar
        Rectangle {
            id: side
            visible: fs.options.showSidebar
            x: 10; y: 10; width: 196; height: parent.height - 20
            radius: 14
            color: "#0dffffff"
            DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 3
                Text {
                    text: "Files"; color: win.ink; font.pixelSize: 21; font.weight: Font.DemiBold
                    Layout.leftMargin: 8; Layout.topMargin: 6; Layout.bottomMargin: 12
                }
                Repeater {
                    model: fs.places
                    delegate: AbstractButton {
                        id: place
                        required property var modelData
                        readonly property bool current: fs.path === modelData.path
                        Layout.fillWidth: true
                        implicitHeight: 36
                        onClicked: fs.go(modelData.path)
                        background: Rectangle {
                            radius: 10
                            color: place.current ? Qt.alpha(win.accent, 0.2) : place.hovered ? win.hover : "transparent"
                        }
                        contentItem: Row {
                            leftPadding: 10; spacing: 11
                            Image {
                                source: "image://icon/" + place.modelData.icon
                                sourceSize: Qt.size(20, 20); anchors.verticalCenter: parent.verticalCenter
                            }
                            Text {
                                text: place.modelData.name; color: place.current ? "white" : "#c4c8d4"
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }
        }

        ColumnLayout {
            anchors { left: side.visible ? side.right : parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 10 }
            spacing: 8

            // Toolbar; empty space drags the window
            Item {
                Layout.fillWidth: true
                implicitHeight: 40
                DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }
                TapHandler { onDoubleTapped: win.toggleMax() }

                RowLayout {
                    anchors.fill: parent
                    spacing: 4
                    RoundButton2 { symbol: "‹"; enabled: fs.canBack; onClicked: fs.back() }
                    RoundButton2 { symbol: "›"; enabled: fs.canForward; onClicked: fs.forward() }
                    ListView {
                        Layout.fillWidth: true
                        Layout.leftMargin: 6
                        implicitHeight: 32
                        orientation: ListView.Horizontal
                        interactive: false
                        clip: true
                        model: fs.crumbs
                        onCountChanged: Qt.callLater(positionViewAtEnd)
                        delegate: AbstractButton {
                            id: crumb
                            required property var modelData
                            required property int index
                            readonly property bool last: index === ListView.view.count - 1
                            height: 32
                            leftPadding: 8; rightPadding: 8
                            onClicked: fs.go(modelData.path)
                            background: Rectangle { radius: 9; color: crumb.hovered ? win.hover : "transparent" }
                            contentItem: Text {
                                text: crumb.modelData.name + (crumb.last ? "" : "   /")
                                color: crumb.last ? win.ink : win.dim
                                font.weight: crumb.last ? Font.DemiBold : Font.Normal
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                    TextField {
                        id: search
                        implicitWidth: 180
                        implicitHeight: 34
                        placeholderText: "Search this folder"
                        placeholderTextColor: win.dim
                        color: win.ink
                        leftPadding: 12
                        selectionColor: win.accent
                        onTextEdited: fs.setFilter(text)
                        Keys.onEscapePressed: { clear(); fs.setFilter(""); grid.forceActiveFocus() }
                        background: Rectangle {
                            radius: 17; color: "#10ffffff"
                            border.color: search.activeFocus ? win.accent : "transparent"
                        }
                    }
                    RoundButton2 { symbol: "+"; onClicked: win.ask("New folder", "", n => fs.newFolder(n)) }
                    AbstractButton {
                        id: gear
                        implicitWidth: 34; implicitHeight: 34
                        onClicked: settings.open()
                        background: Rectangle { radius: 10; color: gear.hovered ? win.hover : "transparent" }
                        contentItem: Item {
                            Image { anchors.centerIn: parent; source: "image://icon/configure"; sourceSize: Qt.size(18, 18) }
                        }
                    }
                    Item { implicitWidth: 8 }
                    WinButton { kind: "minimize"; onClicked: win.showMinimized() }
                    WinButton { kind: win.maxed ? "restore" : "maximize"; onClicked: win.toggleMax() }
                    WinButton { kind: "close"; onClicked: win.close() }
                }
            }

            GridView {
                id: grid
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                cellWidth: win.listView ? width : Math.floor(width / Math.max(1, Math.floor(width / (win.iconSize + 62))))
                cellHeight: win.listView ? 44 : win.iconSize + (fs.options.showDetails ? 66 : 50)
                model: fs.entries
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                TapHandler {
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onTapped: (point, button) => {
                        if (grid.indexAt(point.position.x, point.position.y + grid.contentY) >= 0) return
                        win.selected = ""
                        grid.forceActiveFocus()
                        if (button === Qt.RightButton) { win.menuEntry = null; menu.popup() }
                    }
                }

                delegate: Item {
                    id: cell
                    required property var modelData
                    width: grid.cellWidth
                    height: grid.cellHeight

                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 4
                        radius: 14
                        color: win.selected === cell.modelData.path ? Qt.alpha(win.accent, 0.22) : mouse.containsMouse ? win.hover : "transparent"
                        border.color: win.selected === cell.modelData.path ? Qt.alpha(win.accent, 0.5) : "transparent"

                        Item {
                            id: art
                            width: win.listView ? 26 : win.iconSize
                            height: width
                            x: win.listView ? 12 : (parent.width - width) / 2
                            y: win.listView ? (parent.height - height) / 2 : 10
                            Image {
                                anchors.fill: parent
                                visible: cell.modelData.thumb === ""
                                source: "image://icon/" + cell.modelData.icon
                                sourceSize: Qt.size(art.width, art.width)
                            }
                            Image {
                                anchors.fill: parent
                                visible: cell.modelData.thumb !== ""
                                source: cell.modelData.thumb
                                sourceSize: Qt.size(192, 192)
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                            }
                        }
                        Text {
                            x: win.listView ? 50 : 6
                            y: win.listView ? (parent.height - height) / 2 : art.y + art.height + 7
                            width: win.listView ? parent.width - (fs.options.showDates ? 280 : 160) : parent.width - 12
                            text: cell.modelData.label
                            textFormat: Text.PlainText
                            color: win.ink
                            elide: Text.ElideMiddle
                            horizontalAlignment: win.listView ? Text.AlignLeft : Text.AlignHCenter
                        }
                        Text {
                            x: win.listView ? parent.width - width - 14 : (parent.width - width) / 2
                            y: win.listView ? (parent.height - height) / 2 : parent.height - height - 7
                            visible: fs.options.showDetails
                            text: cell.modelData.detail
                            color: win.dim
                            font.pixelSize: 11
                        }
                        Text {
                            visible: win.listView && fs.options.showDates
                            x: parent.width - width - (fs.options.showDetails ? 110 : 14)
                            anchors.verticalCenter: parent.verticalCenter
                            text: cell.modelData.date
                            color: win.dim
                            font.pixelSize: 11
                        }
                    }
                    MouseArea {
                        id: mouse
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: event => {
                            grid.forceActiveFocus()
                            win.selected = cell.modelData.path
                            if (event.button === Qt.RightButton) { win.menuEntry = cell.modelData; menu.popup() }
                            else if (fs.options.singleClick) fs.open(cell.modelData.path)
                        }
                        onDoubleClicked: event => { if (event.button === Qt.LeftButton && !fs.options.singleClick) fs.open(cell.modelData.path) }
                    }
                }

                Text {
                    anchors.centerIn: parent
                    visible: grid.count === 0
                    text: search.text !== "" ? "No matches" : "This folder is empty"
                    color: win.dim
                    font.pixelSize: 15
                }
            }

            Text {
                visible: fs.options.showStatus
                text: grid.count + (grid.count === 1 ? " item" : " items") + (fs.options.showHidden ? "  ·  showing hidden" : "")
                color: win.dim
                font.pixelSize: 11
                Layout.leftMargin: 8
            }
        }

        // Resize from the bottom-right corner
        MouseArea {
            anchors { right: parent.right; bottom: parent.bottom }
            width: 18; height: 18
            enabled: !win.maxed
            cursorShape: Qt.SizeFDiagCursor
            onPressed: win.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
        }

        Rectangle {
            id: toast
            property alias text: toastText.text
            visible: false
            anchors { bottom: parent.bottom; bottomMargin: 22; horizontalCenter: parent.horizontalCenter }
            width: toastText.implicitWidth + 32; height: 38; radius: 19
            color: "#e5484d"
            Text { id: toastText; anchors.centerIn: parent; color: "white"; textFormat: Text.PlainText }
            Timer { id: toastTimer; interval: 3500; onTriggered: toast.visible = false }
        }
    }

    component Entry: MenuItem {
        id: entry
        implicitWidth: 190
        implicitHeight: visible ? 34 : 0
        contentItem: Text { text: entry.text; color: win.ink; verticalAlignment: Text.AlignVCenter; leftPadding: 8 }
        background: Rectangle { radius: 8; color: entry.highlighted ? Qt.alpha(win.accent, 0.33) : "transparent" }
    }

    Menu {
        id: menu
        padding: 6
        background: Rectangle { implicitWidth: 202; radius: 12; color: "#1c1f2e"; border.color: "#26ffffff" }
        Entry { text: "Open"; visible: win.menuEntry !== null; onTriggered: fs.open(win.menuEntry.path) }
        Entry {
            text: "Rename…"; visible: win.menuEntry !== null
            onTriggered: { const e = win.menuEntry; win.ask("Rename", e.name, n => fs.rename(e.path, n)) }
        }
        Entry { text: "Move to Trash"; visible: win.menuEntry !== null; onTriggered: win.trash(win.menuEntry.path) }
        Entry { text: "New folder…"; onTriggered: win.ask("New folder", "", n => fs.newFolder(n)) }
        Entry { text: fs.options.showHidden ? "Hide hidden files" : "Show hidden files"; onTriggered: fs.toggleHidden() }
    }

    Popup {
        id: namer
        property string heading
        property var action
        anchors.centerIn: Overlay.overlay
        width: 320
        padding: 18
        modal: true
        focus: true
        onOpened: { field.forceActiveFocus(); field.selectAll() }
        background: Rectangle { radius: 16; color: "#1c1f2e"; border.color: "#33ffffff" }
        contentItem: ColumnLayout {
            spacing: 12
            Text { text: namer.heading; color: win.ink; font.pixelSize: 15; font.weight: Font.DemiBold }
            TextField {
                id: field
                Layout.fillWidth: true
                color: win.ink
                selectionColor: win.accent
                leftPadding: 10
                implicitHeight: 36
                background: Rectangle { radius: 10; color: "#10ffffff"; border.color: win.accent }
                onAccepted: { namer.action(text); namer.close() }
            }
            Text { text: "Enter to confirm, Esc to cancel"; color: win.dim; font.pixelSize: 11 }
        }
    }

    component Pill: AbstractButton {
        id: pill
        property bool on: false
        implicitHeight: 30
        leftPadding: 13; rightPadding: 13
        background: Rectangle {
            radius: 15
            color: pill.on ? win.accent : pill.hovered ? "#22ffffff" : "#10ffffff"
            border.color: pill.activeFocus ? "white" : "transparent"
        }
        contentItem: Text { text: pill.text; color: win.ink; verticalAlignment: Text.AlignVCenter }
    }

    SettingsPanel {
        id: settings
        accent: win.accent
        ink: win.ink
        muted: win.dim
        adminStatus: win.adminStatus
        onAboutToShow: win.adminStatus = ""
    }

    Popup {
        id: confirm
        property string path
        anchors.centerIn: Overlay.overlay
        width: 340
        padding: 18
        modal: true
        focus: true
        background: Rectangle { radius: 16; color: "#1c1f2e"; border.color: "#33ffffff" }
        contentItem: ColumnLayout {
            spacing: 12
            Text {
                Layout.fillWidth: true
                text: "Move “" + confirm.path.split("/").pop() + "” to the Trash?"
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: win.ink
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Pill { text: "Cancel"; onClicked: confirm.close() }
                Pill { text: "Move to Trash"; on: true; onClicked: { fs.trash(confirm.path); confirm.close() } }
            }
        }
    }
}
