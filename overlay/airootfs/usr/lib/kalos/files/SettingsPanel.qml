// KalOS Files settings: categories on the left, their options on the right.
// Changes apply and are saved immediately (fs.setOption).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: panel

    property color accent
    property color ink
    property color muted
    property string adminStatus
    property int page: 0
    readonly property var pages: ["Appearance", "Layout", "Sorting", "Behaviour", "Advanced", "About"]

    anchors.centerIn: Overlay.overlay
    width: Math.min(660, parent.width - 32)
    height: Math.min(500, parent.height - 32)
    padding: 0
    modal: true
    focus: true
    onPageChanged: scroller.contentY = 0
    onOpened: tabs.itemAt(page).forceActiveFocus()
    Overlay.modal: Rectangle { color: "#99060810" }
    background: Rectangle { radius: 18; color: "#1b1d2a"; border.color: "#26ffffff" }

    component Label2: Text {
        color: panel.ink
        font.family: "Inter"
        font.pixelSize: 13
    }

    // A group of rows on one rounded card
    component Card: Rectangle {
        default property alias rows: inner.data
        Layout.fillWidth: true
        implicitHeight: inner.implicitHeight + 8
        radius: 14
        color: "#0dffffff"
        ColumnLayout {
            id: inner
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 4 }
            spacing: 0
        }
    }

    // Title and explanation on the left, a control on the right
    component Setting: RowLayout {
        id: row
        property string title
        property string about
        Layout.fillWidth: true
        Layout.leftMargin: 10
        Layout.rightMargin: 10
        Layout.topMargin: 8
        Layout.bottomMargin: 8
        spacing: 12
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 1
            Label2 { text: row.title; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Label2 {
                visible: row.about !== ""; text: row.about; color: panel.muted; font.pixelSize: 11
                Layout.fillWidth: true; wrapMode: Text.Wrap
            }
        }
    }

    component Toggle: Setting {
        id: toggle
        property string key
        property bool inverted: false  // the switch shows the opposite of the stored value
        readonly property bool on: fs.options[key] !== inverted
        AbstractButton {
            id: knob
            implicitWidth: 40
            implicitHeight: 22
            Accessible.name: toggle.title
            Accessible.role: Accessible.CheckBox
            Accessible.checked: toggle.on
            onClicked: fs.setOption(toggle.key, !fs.options[toggle.key])
            Keys.onReturnPressed: clicked()
            background: Rectangle {
                radius: 11
                color: toggle.on ? panel.accent : "#2effffff"
                border.width: knob.visualFocus ? 2 : 0
                border.color: "white"
                Behavior on color { ColorAnimation { duration: 120 } }
                Rectangle {
                    width: 16; height: 16; radius: 8; y: 3
                    x: toggle.on ? parent.width - width - 3 : 3
                    Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                }
            }
        }
    }

    // One of several values, side by side
    component Choice: Setting {
        id: choice
        property string key
        property var values
        Rectangle {
            implicitWidth: segments.implicitWidth + 6
            implicitHeight: 32
            radius: 10
            color: "#12ffffff"
            Row {
                id: segments
                anchors.centerIn: parent
                spacing: 2
                Repeater {
                    model: choice.values
                    delegate: AbstractButton {
                        id: segment
                        required property var modelData
                        readonly property bool current: fs.options[choice.key] === modelData.value
                        height: 26
                        leftPadding: 11
                        rightPadding: 11
                        onClicked: fs.setOption(choice.key, modelData.value)
                        Keys.onReturnPressed: clicked()
                        background: Rectangle {
                            radius: 8
                            color: segment.current ? panel.accent : segment.hovered ? "#1affffff" : "transparent"
                            border.width: segment.visualFocus ? 2 : 0
                            border.color: "white"
                        }
                        contentItem: Label2 { text: segment.modelData.name; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
                    }
                }
            }
        }
    }

    component Button2: AbstractButton {
        id: button
        implicitHeight: 30
        leftPadding: 14
        rightPadding: 14
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 10
            color: button.hovered ? "#26ffffff" : "#16ffffff"
            border.width: button.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: Label2 { text: button.text; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
    }

    contentItem: RowLayout {
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 158
            Layout.margins: 8
            radius: 12
            color: "#0affffff"
            ColumnLayout {
                anchors { fill: parent; margins: 8 }
                spacing: 3
                Label2 { text: "Settings"; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.margins: 6; Layout.bottomMargin: 10 }
                Repeater {
                    id: tabs
                    model: panel.pages
                    delegate: AbstractButton {
                        id: tab
                        required property string modelData
                        required property int index
                        readonly property bool current: panel.page === index
                        Layout.fillWidth: true
                        implicitHeight: 34
                        onClicked: panel.page = index
                        Keys.onReturnPressed: clicked()
                        background: Rectangle {
                            radius: 9
                            color: tab.current ? Qt.alpha(panel.accent, 0.25) : tab.hovered ? "#14ffffff" : "transparent"
                            border.width: tab.visualFocus ? 2 : 0
                            border.color: "white"
                        }
                        contentItem: Label2 { text: tab.modelData; leftPadding: 8; verticalAlignment: Text.AlignVCenter }
                    }
                }
                Item { Layout.fillHeight: true }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 12
            Layout.leftMargin: 4
            spacing: 10

            RowLayout {
                Label2 { text: panel.pages[panel.page]; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true; Layout.leftMargin: 4 }
                AbstractButton {
                    id: closer
                    implicitWidth: 28; implicitHeight: 28
                    Accessible.name: "Close settings"
                    onClicked: panel.close()
                    background: Rectangle { radius: 9; color: closer.hovered ? "#e5484d" : "transparent" }
                    contentItem: Image { source: "file:///usr/share/aurorae/themes/KalOS/close.svg"; sourceClipRect: Qt.rect(0, 0, 28, 28) }
                }
            }

            Flickable {
                id: scroller
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                contentWidth: width
                contentHeight: stack.height
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                Item {
                    id: stack
                    width: scroller.width - 8
                    height: [look, layout, sorting, behaviour, advanced, about][panel.page].implicitHeight

                    ColumnLayout {
                        id: look
                        visible: panel.page === 0
                        width: parent.width
                        spacing: 10
                        Card {
                            Choice { title: "View"; key: "view"; values: [{name: "Grid", value: "grid"}, {name: "List", value: "list"}] }
                            Choice {
                                title: "Icon size"; about: "Used by the grid view"; key: "iconSize"
                                values: [{name: "Small", value: 48}, {name: "Medium", value: 66}, {name: "Large", value: 96}]
                            }
                        }
                        Card {
                            Setting {
                                title: "Accent colour"
                                Row {
                                    spacing: 8
                                    Repeater {
                                        model: [{name: "Violet", value: "#7c6cff"}, {name: "Blue", value: "#3b82f6"},
                                                {name: "Teal", value: "#0f9d8a"}, {name: "Pink", value: "#d9468f"},
                                                {name: "Orange", value: "#d9731a"}]
                                        delegate: AbstractButton {
                                            id: swatch
                                            required property var modelData
                                            readonly property bool current: fs.options.accent === modelData.value
                                            width: 24; height: 24
                                            Accessible.name: modelData.name
                                            onClicked: fs.setOption("accent", modelData.value)
                                            Keys.onReturnPressed: clicked()
                                            background: Rectangle {
                                                radius: 12
                                                color: swatch.modelData.value
                                                border.width: swatch.current || swatch.visualFocus ? 2 : 0
                                                border.color: "white"
                                            }
                                        }
                                    }
                                }
                            }
                            Toggle { title: "Glass window"; about: "Let the desktop show through slightly"; key: "solid"; inverted: true }
                            Toggle { title: "Picture previews"; about: "Show images instead of a file icon"; key: "thumbnails" }
                        }
                    }

                    ColumnLayout {
                        id: layout
                        visible: panel.page === 1
                        width: parent.width
                        spacing: 10
                        Card {
                            Toggle { title: "Sidebar"; about: "Shortcuts to your main folders"; key: "showSidebar" }
                            Toggle { title: "Item count bar"; about: "The line at the bottom of the window"; key: "showStatus" }
                        }
                        Card {
                            Toggle { title: "File details"; about: "Size or type next to each name"; key: "showDetails" }
                            Toggle { title: "Count folder contents"; about: "Show “5 items” instead of “Folder”"; key: "folderCounts" }
                            Toggle { title: "Dates in list view"; about: "When each item was last changed"; key: "showDates" }
                        }
                        Card {
                            Toggle { title: "File extensions"; about: "The ending of a name, such as .txt"; key: "showExtensions" }
                            Toggle { title: "Hidden files"; about: "Names starting with a dot (Ctrl+H)"; key: "showHidden" }
                        }
                    }

                    ColumnLayout {
                        id: sorting
                        visible: panel.page === 2
                        width: parent.width
                        spacing: 10
                        Card {
                            Choice {
                                title: "Sort by"; key: "sortBy"
                                values: [{name: "Name", value: "name"}, {name: "Size", value: "size"},
                                         {name: "Newest", value: "modified"}, {name: "Type", value: "type"}]
                            }
                            Toggle { title: "Reverse order"; key: "reverse" }
                            Toggle { title: "Folders first"; about: "Keep folders above files"; key: "foldersFirst" }
                        }
                    }

                    ColumnLayout {
                        id: behaviour
                        visible: panel.page === 3
                        width: parent.width
                        spacing: 10
                        Card {
                            Choice {
                                title: "Open in"; about: "Folder shown at start"; key: "startIn"
                                values: [{name: "Home", value: "home"}, {name: "Last used", value: "last"},
                                         {name: "Downloads", value: "downloads"}]
                            }
                            Toggle { title: "Remember window size"; key: "rememberSize" }
                        }
                        Card {
                            Toggle { title: "Single click to open"; about: "Right-click still selects without opening"; key: "singleClick" }
                            Toggle { title: "Ask before Trash"; about: "Confirm before moving something to the Trash"; key: "confirmTrash" }
                        }
                    }

                    ColumnLayout {
                        id: advanced
                        visible: panel.page === 4
                        width: parent.width
                        spacing: 10
                        Card {
                            Setting {
                                title: "Administrator prompt"
                                about: panel.adminStatus !== "" ? panel.adminStatus : "Opens the password window; changes nothing"
                                Button2 { text: "Test"; onClicked: fs.testAdmin() }
                            }
                            Setting {
                                title: "Reset settings"
                                about: "Put every option here back to how it started"
                                Button2 { text: "Reset"; onClicked: fs.resetOptions() }
                            }
                        }
                        Card {
                            Setting {
                                title: "Shortcuts"
                                about: "Ctrl+F search · Ctrl+H hidden files · Ctrl+Shift+N new folder\nF2 rename · Delete trash · Alt+Up parent folder · Ctrl+, settings"
                            }
                        }
                    }

                    ColumnLayout {
                        id: about
                        visible: panel.page === 5
                        width: parent.width
                        spacing: 10
                        Card {
                            Setting {
                                title: "KalOS Files"; about: "The file explorer made for KalOS"
                                Label2 { text: "Version " + fs.appVersion; color: panel.muted }
                            }
                        }
                        Card {
                            Repeater {
                                model: fs.versions
                                delegate: Setting {
                                    required property var modelData
                                    title: modelData.name
                                    Label2 { text: modelData.value; color: panel.muted; textFormat: Text.PlainText }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
