// KalOS Settings. "sys" is main.py: sys.data holds the current page's values, sys.set changes one.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../common"

ApplicationWindow {
    id: win
    width: 940
    height: 620
    minimumWidth: 760
    minimumHeight: 480
    visible: true
    title: "KalOS Settings"
    color: "#15161f"
    font.family: "Inter"
    font.pixelSize: 13

    readonly property color accent: "#7c6cff"
    readonly property color ink: "#eef0f8"
    readonly property color muted: "#959bb0"
    readonly property var d: sys.data

    readonly property var pages: [
        {id: "appearance", name: "Appearance", tint: "#7c6cff", about: "Wallpaper, windows and colour warmth",
         words: "wallpaper background night light animation window buttons theme"},
        {id: "dock", name: "Taskbar & Top Bar", tint: "#3b82f6", about: "How the bars look and behave",
         words: "panel dock top bar taskbar float hide center align"},
        {id: "display", name: "Display", tint: "#0f9d8a", about: "Brightness, resolution and scale",
         words: "screen monitor brightness resolution scale zoom"},
        {id: "sound", name: "Sound", tint: "#d9468f", about: "Volume and where sound plays",
         words: "audio volume speaker microphone mute output"},
        {id: "network", name: "Network", tint: "#2563eb", about: "Connections, Wi-Fi and Bluetooth",
         words: "internet wifi ethernet bluetooth ip address"},
        {id: "clock", name: "Date & Time", tint: "#8b5cf6", about: "The clock on the top bar and its calendar",
         words: "clock time date calendar seconds 24 hour format timezone week"},
        {id: "power", name: "Power & Lock", tint: "#d9731a", about: "When the screen sleeps and locks",
         words: "sleep lock password screen off energy"},
        {id: "keyboard", name: "Keyboard", tint: "#64748b", about: "Typing layout", words: "language layout typing"},
        {id: "mouse", name: "Mouse & Touchpad", tint: "#0891b2", about: "Pointer speed, scrolling and buttons",
         words: "mouse touchpad pointer cursor speed scroll left handed tap"},
        {id: "windows", name: "Windows & Desktops", tint: "#4f46e5", about: "How windows behave",
         words: "window focus title bar tile maximise virtual desktop workspace"},
        {id: "themes", name: "Icons & Text", tint: "#c026d3", about: "Icons, pointer and text size",
         words: "icon theme cursor pointer size font text"},
        {id: "notifications", name: "Notifications", tint: "#e11d48", about: "Popups and quiet time",
         words: "notification do not disturb popup bell"},
        {id: "apps", name: "Apps", tint: "#16a34a", about: "Which app opens what, and what starts with you",
         words: "default application browser startup autostart open with"},
        {id: "accessibility", name: "Accessibility", tint: "#0284c7", about: "Help with typing and seeing",
         words: "sticky slow bounce keys zoom invert colours"},
        {id: "users", name: "Users", tint: "#b45309", about: "Accounts and passwords",
         words: "user account password name add"},
        {id: "launcher", name: "Launcher", tint: "#7c6cff", about: "The KalOS menu on the taskbar",
         words: "launcher start menu apps pinned search"},
        {id: "bluetooth", name: "Bluetooth", tint: "#2563eb", about: "Headphones, mice and other devices",
         words: "bluetooth pair headphones device"},
        {id: "printers", name: "Printers", tint: "#475569", about: "Add and manage printers",
         words: "print printer scanner cups"},
        {id: "devices", name: "Touch, Tablet & Games", tint: "#0891b2", about: "Touchscreens, drawing tablets and controllers",
         words: "touch screen tablet pen stylus game controller joystick"},
        {id: "look", name: "Themes & Colours", tint: "#9333ea", about: "Themes, colours, title bars and pictures",
         words: "theme colour color scheme style decoration splash sound wallpaper lock screen"},
        {id: "fonts", name: "Fonts", tint: "#c026d3", about: "Which fonts are used, and how they are drawn",
         words: "font family size smoothing antialias install"},
        {id: "shortcuts", name: "Shortcuts", tint: "#64748b", about: "Keys that do things from anywhere",
         words: "keyboard shortcut hotkey global"},
        {id: "behaviour", name: "Window Behaviour", tint: "#4f46e5", about: "Window actions, Alt+Tab, corners and rules",
         words: "alt tab switcher corner edge rule snap xwayland"},
        {id: "effects", name: "Effects & Scripts", tint: "#7c3aed", about: "Animations and window manager add-ons",
         words: "effect blur wobbly script plugin kwin"},
        {id: "workspace", name: "General & Session", tint: "#0f766e", about: "Clicking, signing out, activities and services",
         words: "single click logout session restore activity service background"},
        {id: "search", name: "Search & Privacy", tint: "#0d9488", about: "File search, web search, history and feedback",
         words: "search index baloo krunner web recent history privacy feedback"},
        {id: "region", name: "Region & Language", tint: "#2563eb", about: "Languages, formats and spelling",
         words: "language locale region format currency spell dictionary"},
        {id: "storage", name: "Storage & Folders", tint: "#b45309", about: "Disks, removable drives and your folders",
         words: "disk space drive usb mount folder downloads"},
        {id: "login", name: "Login Screen", tint: "#6d28d9", about: "The screen you sign in on",
         words: "sddm login automatic sign in greeter"},
        {id: "updates", name: "Software Update", tint: "#7c6cff", about: "New versions of KalOS",
         words: "update upgrade new version release software"},
        {id: "about", name: "About", tint: "#475569", about: "This computer and KalOS",
         words: "version memory processor storage information"}
    ]
    readonly property var categories: [
        {name: "Connections", pages: ["network", "bluetooth", "printers"]},
        {name: "Personalise", pages: ["appearance", "look", "fonts", "themes", "dock", "launcher", "login"]},
        {name: "Desktop", pages: ["windows", "behaviour", "effects", "workspace", "shortcuts", "notifications", "search"]},
        {name: "Hardware", pages: ["display", "sound", "keyboard", "mouse", "devices", "power", "storage"]},
        {name: "System", pages: ["updates", "apps", "users", "clock", "region", "accessibility", "about"]}
    ]
    // Which categories are open. Starts with the one holding the current page.
    property var opened: ({})
    function categoryOf(page) { return categories.find(c => c.pages.includes(page)) || categories[0] }
    function flip(name) {
        const copy = Object.assign({}, opened)
        copy[name] = !copy[name]
        opened = copy
    }
    function reveal(page) { if (!opened[categoryOf(page).name]) flip(categoryOf(page).name) }
    Component.onCompleted: reveal(sys.page)
    // closing while an update runs could leave the system half updated
    onClosing: close => { if (upd.busy) { close.accepted = false; sys.open("updates") } }
    Connections { target: sys; function onPageChanged() { win.reveal(sys.page) } }

    // The sidebar: headings, and under the open ones their pages. Searching shows every match.
    readonly property var sidebar: {
        const wanted = search.text.trim().toLowerCase()
        const list = []
        for (const category of categories) {
            const inside = category.pages.map(id => pages.find(p => p.id === id))
                .filter(p => (p.name + " " + p.words + " " + category.name).toLowerCase().includes(wanted))
            if (!inside.length) continue
            const open = wanted !== "" || opened[category.name] === true
            list.push({header: true, name: category.name, open: open})
            if (open) for (const p of inside) list.push(p)
        }
        return list
    }

    readonly property var current: pages.find(p => p.id === sys.page) || pages[0]
    readonly property var pageViews: ({appearance: appearancePage, dock: dockPage, display: displayPage,
        sound: soundPage, network: networkPage, clock: clockPage, power: powerPage, keyboard: keyboardPage,
        about: aboutPage, updates: updatesPage})

    // Things that can change elsewhere are re-read while their page is open.
    Timer {
        interval: 4000
        repeat: true
        running: win.active && ["sound", "network", "display"].includes(sys.page)
                 && !(win.activeFocusItem instanceof TextInput)
        onTriggered: sys.refresh()
    }
    Shortcut { sequence: "Ctrl+F"; onActivated: search.forceActiveFocus() }

    // ------------------------------------------------------------------ building blocks

    component Label2: Text {
        color: win.ink
        font.family: "Inter"
        font.pixelSize: 13
        textFormat: Text.PlainText
    }

    component Heading: Label2 {
        color: win.muted
        font.pixelSize: 11
        font.weight: Font.DemiBold
        Layout.leftMargin: 6
        Layout.topMargin: 6
    }

    component Card: Rectangle {
        default property alias rows: inner.data
        Layout.fillWidth: true
        implicitHeight: inner.implicitHeight + 12
        radius: 16
        color: "#1e2030"
        border.color: "#12ffffff"
        ColumnLayout {
            id: inner
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }
            spacing: 0
        }
    }

    component Setting: RowLayout {
        id: setting
        property string title
        property string about
        Layout.fillWidth: true
        Layout.margins: 10
        spacing: 14
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Label2 { text: setting.title; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Label2 {
                visible: setting.about !== ""; text: setting.about; color: win.muted; font.pixelSize: 11
                Layout.fillWidth: true; wrapMode: Text.Wrap
            }
        }
    }

    component Toggle: AbstractButton {
        id: toggle
        property bool on: false
        signal flipped(bool value)
        implicitWidth: 44
        implicitHeight: 24
        Accessible.role: Accessible.CheckBox
        Accessible.checked: on
        onClicked: flipped(!on)
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 12
            color: toggle.on ? win.accent : "#2effffff"
            border.width: toggle.visualFocus ? 2 : 0
            border.color: "white"
            Rectangle {
                width: 18; height: 18; radius: 9; y: 3
                x: toggle.on ? parent.width - width - 3 : 3
                Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            }
        }
    }

    component Segmented: Rectangle {
        id: segmented
        property var options: []  // [{name, value}]
        property var value
        signal picked(var value)
        implicitWidth: strip.implicitWidth + 6
        implicitHeight: 34
        radius: 11
        color: "#12ffffff"
        Row {
            id: strip
            anchors.centerIn: parent
            spacing: 2
            Repeater {
                model: segmented.options
                delegate: AbstractButton {
                    id: part
                    required property var modelData
                    readonly property bool chosen: segmented.value === modelData.value
                    height: 28
                    leftPadding: 12
                    rightPadding: 12
                    onClicked: segmented.picked(modelData.value)
                    Keys.onReturnPressed: clicked()
                    background: Rectangle {
                        radius: 9
                        color: part.chosen ? win.accent : part.hovered ? "#1affffff" : "transparent"
                        border.width: part.visualFocus ? 2 : 0
                        border.color: "white"
                    }
                    contentItem: Label2 { text: part.modelData.name; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
                }
            }
        }
    }

    component Button2: AbstractButton {
        id: button
        property bool primary: false
        implicitHeight: 32
        leftPadding: 16
        rightPadding: 16
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 10
            color: button.primary ? win.accent : button.hovered ? "#26ffffff" : "#16ffffff"
            border.width: button.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: Label2 { text: button.text; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter }
    }

    // A slider with its value; follows the system except while being dragged.
    component Level: RowLayout {
        id: level
        property var value  // null when there is nothing to control
        property int lowest: 0
        property int highest: 100
        property int step: 1
        property string unit: "%"
        signal chosen(int value)
        enabled: value !== undefined && value !== null
        spacing: 10
        Slider {
            id: slider
            implicitWidth: 240
            from: level.lowest
            to: level.highest
            stepSize: level.step
            onMoved: send.restart()
            background: Rectangle {
                x: slider.leftPadding
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                width: slider.availableWidth
                height: 6
                radius: 3
                color: "#22ffffff"
                Rectangle { width: slider.visualPosition * parent.width; height: parent.height; radius: 3; color: win.accent }
            }
            handle: Rectangle {
                x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                width: 18; height: 18; radius: 9
                border.width: slider.visualFocus ? 3 : 0
                border.color: win.accent
            }
        }
        Label2 {
            text: level.enabled ? Math.round(slider.value) + level.unit : "Not available"
            color: win.muted
            Layout.minimumWidth: 54
            horizontalAlignment: Text.AlignRight
        }
        Binding { target: slider; property: "value"; value: level.value; when: level.enabled && !slider.pressed && !send.running; restoreMode: Binding.RestoreNone }
        Timer { id: send; interval: 180; onTriggered: level.chosen(Math.round(slider.value)) }
    }

    // A row in a pick-one list
    component Option: AbstractButton {
        id: option
        property bool chosen: false
        Layout.fillWidth: true
        implicitHeight: 40
        leftPadding: 12
        rightPadding: 12
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 10
            color: option.chosen ? Qt.alpha(win.accent, 0.2) : option.hovered ? "#12ffffff" : "transparent"
            border.width: option.visualFocus ? 2 : 0
            border.color: "white"
        }
        contentItem: RowLayout {
            Label2 { text: option.text; Layout.fillWidth: true; elide: Text.ElideRight }
            Rectangle {
                width: 16; height: 16; radius: 8
                color: "transparent"
                border.width: option.chosen ? 5 : 2
                border.color: option.chosen ? win.accent : "#55ffffff"
            }
        }
    }

    component Facts: Card {
        id: facts
        property var items: []
        Repeater {
            model: facts.items
            delegate: Setting {
                required property var modelData
                title: modelData.name
                Label2 { text: modelData.value; color: win.muted; elide: Text.ElideMiddle; Layout.maximumWidth: 360 }
            }
        }
    }

    component Field: TextField {
        implicitWidth: 220
        implicitHeight: 34
        color: win.ink
        leftPadding: 10
        placeholderTextColor: win.muted
        selectionColor: win.accent
        background: Rectangle { radius: 10; color: "#12ffffff"; border.color: parent.activeFocus ? win.accent : "transparent" }
    }

    component Choice: ComboBox {
        id: choice
        implicitWidth: 240
        implicitHeight: 34
        textRole: "name"
        font.family: "Inter"
        font.pixelSize: 12
        palette.text: win.ink
        palette.buttonText: win.ink
        palette.button: "#2a2d40"
        palette.window: "#23253a"
        palette.base: "#23253a"
        palette.highlight: win.accent
        palette.highlightedText: "white"
        palette.windowText: win.ink
        palette.mid: "#2a2d40"
        palette.light: "#34374d"
        palette.midlight: "#34374d"
        palette.dark: win.ink
        background: Rectangle { radius: 10; color: "#1affffff"; border.color: choice.visualFocus ? win.accent : "transparent" }
    }

    // One row of a page that the backend describes as data (see more.py)
    component DataRow: ColumnLayout {
        id: dataRow
        property var row
        Layout.fillWidth: true
        spacing: 0
        Image {
            visible: dataRow.row.type === "preview"
            Layout.fillWidth: true
            Layout.preferredHeight: visible ? width * 10 / 16 : 0
            Layout.margins: 8
            source: dataRow.row.type === "preview" ? dataRow.row.value : ""
            sourceSize: Qt.size(1280, 800)
            fillMode: Image.PreserveAspectFit
            Accessible.name: "Preview of the login screen"
        }
        Setting {
            visible: dataRow.row.type !== "preview"
            title: dataRow.row.title || ""
            about: dataRow.row.about || ""
            Loader {
                active: dataRow.row.type !== "form"
                sourceComponent: ({toggle: toggleControl, segmented: segmentedControl, slider: sliderControl,
                                   select: selectControl, button: buttonControl, info: infoControl})[dataRow.row.type] || null
            }
        }
        Component { id: toggleControl; Toggle { on: dataRow.row.value === true; onFlipped: v => sys.set(dataRow.row.key, v) } }
        Component {
            id: segmentedControl
            Segmented { options: dataRow.row.options; value: dataRow.row.value; onPicked: v => sys.set(dataRow.row.key, v) }
        }
        Component {
            id: sliderControl
            Level {
                value: dataRow.row.value; lowest: dataRow.row.min; highest: dataRow.row.max; unit: dataRow.row.unit
                onChosen: v => sys.set(dataRow.row.key, v)
            }
        }
        Component {
            id: selectControl
            Choice {
                model: dataRow.row.options
                currentIndex: dataRow.row.options.findIndex(o => o.value === dataRow.row.value)
                onActivated: index => sys.set(dataRow.row.key, dataRow.row.options[index].value)
            }
        }
        Component {
            id: buttonControl
            Button2 { text: dataRow.row.label; onClicked: sys.set(dataRow.row.key, dataRow.row.value) }
        }
        Component { id: infoControl; Label2 { text: dataRow.row.value; color: win.muted; elide: Text.ElideMiddle; width: Math.min(implicitWidth, 300) } }

        Flow {
            id: entry
            visible: dataRow.row.type === "form"
            Layout.fillWidth: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            Layout.bottomMargin: 10
            spacing: 8
            function send() {
                const values = {}
                for (let i = 0; i < boxes.count; ++i) {
                    values[boxes.itemAt(i).modelData.id] = boxes.itemAt(i).text
                    if (boxes.itemAt(i).modelData.secret) boxes.itemAt(i).clear()
                }
                sys.set(dataRow.row.key, values)
            }
            Repeater {
                id: boxes
                model: dataRow.row.fields || []
                delegate: Field {
                    required property var modelData
                    placeholderText: modelData.hint
                    echoMode: modelData.secret ? TextInput.Password : TextInput.Normal
                    Accessible.name: modelData.hint
                    onAccepted: entry.send()
                }
            }
            Button2 { text: dataRow.row.label || ""; primary: true; onClicked: entry.send() }
        }
    }

    // ------------------------------------------------------------------ pages

    Component {
        id: appearancePage
        ColumnLayout {
            spacing: 10
            Heading { text: "WALLPAPER" }
            Card {
                Flow {
                    Layout.fillWidth: true
                    Layout.margins: 8
                    spacing: 10
                    Repeater {
                        model: win.d.wallpapers || []
                        delegate: AbstractButton {
                            id: paper
                            required property var modelData
                            readonly property bool chosen: win.d.wallpaper === modelData.path
                            width: 150
                            height: 96
                            Accessible.name: modelData.path.split("/").pop()
                            onClicked: sys.set("wallpaper", modelData.path)
                            Keys.onReturnPressed: clicked()
                            background: Rectangle {
                                radius: 12
                                color: "#101120"
                                border.width: paper.chosen || paper.visualFocus ? 3 : 1
                                border.color: paper.chosen ? win.accent : paper.visualFocus ? "white" : "#22ffffff"
                            }
                            contentItem: Item {
                                Image {
                                    anchors { fill: parent; margins: 5 }
                                    source: paper.modelData.url
                                    sourceSize: Qt.size(300, 200)
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    clip: true
                                }
                            }
                        }
                    }
                }
                Label2 {
                    text: "Pictures you put in your Pictures folder also appear here."
                    color: win.muted; font.pixelSize: 11; Layout.margins: 10; Layout.topMargin: 0
                }
            }
            Heading { text: "WINDOWS" }
            Card {
                Setting {
                    title: "Window buttons"; about: "Which side close and minimise sit on"
                    Segmented {
                        options: [{name: "Left", value: "left"}, {name: "Right", value: "right"}]
                        value: win.d.buttons
                        onPicked: v => sys.set("buttons", v)
                    }
                }
                Setting {
                    title: "Animations"; about: "How quickly windows and menus move"
                    Segmented {
                        options: [{name: "Off", value: 0}, {name: "Fast", value: 0.5}, {name: "Normal", value: 1}, {name: "Slow", value: 1.5}]
                        value: win.d.animation
                        onPicked: v => sys.set("animation", v)
                    }
                }
                Setting {
                    title: "Title bar animation"; about: "The coloured line on the window in use flows"
                    Toggle { on: win.d.titleGradient === true; onFlipped: v => sys.set("titleGradient", v) }
                }
            }
            Heading { text: "NIGHT LIGHT" }
            Card {
                Setting {
                    title: "Night Light"; about: "Warmer colours that are easier on the eyes"
                    Toggle { on: win.d.night === true; onFlipped: v => sys.set("night", v) }
                }
                Setting {
                    title: "Warmth"; about: "Lower is warmer"
                    Level {
                        value: win.d.temperature; lowest: 2000; highest: 6500; step: 100; unit: " K"
                        onChosen: v => sys.set("temperature", v)
                    }
                }
            }
        }
    }

    Component {
        id: dockPage
        ColumnLayout {
            spacing: 10
            Heading { text: "TASKBAR" }
            Card {
                Setting {
                    title: "Icons"; about: "Where the menu and apps sit"
                    Segmented {
                        options: [{name: "Centre", value: "center"}, {name: "Left", value: "left"}]
                        value: win.d.taskbarAlign
                        onPicked: v => sys.set("taskbarAlign", v)
                    }
                }
                Setting {
                    title: "Visibility"; about: "When the taskbar gets out of the way"
                    Segmented {
                        options: [{name: "Always shown", value: "none"}, {name: "Hide for windows", value: "dodgewindows"}, {name: "Auto-hide", value: "autohide"}]
                        value: win.d.dockHiding
                        onPicked: v => sys.set("dockHiding", v)
                    }
                }
                Setting {
                    title: "Size"
                    Segmented {
                        options: [{name: "Small", value: 44}, {name: "Medium", value: 48}, {name: "Large", value: 56}]
                        value: win.d.dockHeight
                        onPicked: v => sys.set("dockHeight", v)
                    }
                }
                Setting {
                    title: "Floating"; about: "Leave a gap between the taskbar and the screen edge"
                    Toggle { on: win.d.dockFloating === true; onFlipped: v => sys.set("dockFloating", v) }
                }
            }
            Heading { text: "TOP BAR" }
            Card {
                Setting {
                    title: "Floating"; about: "Leave a gap around the bar"
                    Toggle { on: win.d.barFloating === true; onFlipped: v => sys.set("barFloating", v) }
                }
            }
        }
    }

    Component {
        id: displayPage
        ColumnLayout {
            spacing: 10
            Card {
                Setting {
                    title: "Brightness"
                    Level { value: win.d.brightness; lowest: 5; onChosen: v => sys.set("brightness", v) }
                }
            }
            Repeater {
                model: win.d.screens || []
                delegate: ColumnLayout {
                    id: screenBox
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Heading { text: screenBox.modelData.name.toUpperCase() }
                    Card {
                        Setting {
                            title: "Scale"; about: "Makes text and controls bigger"
                            Segmented {
                                options: [{name: "100%", value: 1}, {name: "125%", value: 1.25}, {name: "150%", value: 1.5}, {name: "200%", value: 2}]
                                value: screenBox.modelData.scale
                                onPicked: v => sys.tryScreen("scale", screenBox.modelData.name, v)
                            }
                        }
                        Setting {
                            title: "Resolution"; about: "A change is undone unless you keep it"
                            ComboBox {
                                id: modes
                                implicitWidth: 180
                                model: screenBox.modelData.modes
                                textRole: "label"
                                currentIndex: screenBox.modelData.modes.findIndex(m => m.id === screenBox.modelData.mode)
                                onActivated: index => sys.tryScreen("mode", screenBox.modelData.name, screenBox.modelData.modes[index].id)
                                palette.buttonText: win.ink
                                palette.text: win.ink
                                palette.window: "#252839"
                                palette.base: "#252839"
                                palette.button: "#252839"
                                palette.highlight: win.accent
                                palette.highlightedText: "white"
                                palette.light: "#353952"
                                palette.midlight: "#353952"
                            }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: soundPage
        ColumnLayout {
            spacing: 10
            Heading { text: "OUTPUT" }
            Card {
                Setting {
                    title: "Volume"
                    Level { value: win.d.volume; onChosen: v => sys.set("volume", v) }
                }
                Setting {
                    title: "Mute"
                    Toggle { on: win.d.muted === true; onFlipped: v => sys.set("mute", v) }
                }
            }
            Card {
                Repeater {
                    model: win.d.outputs || []
                    delegate: Option {
                        required property var modelData
                        text: modelData.label
                        chosen: win.d.output === modelData.name
                        onClicked: sys.set("output", modelData.name)
                    }
                }
                Label2 { visible: (win.d.outputs || []).length === 0; text: "No sound devices found"; color: win.muted; Layout.margins: 10 }
            }
            Heading { text: "MICROPHONE" }
            Card {
                Setting {
                    title: "Input level"
                    Level { value: win.d.mic; onChosen: v => sys.set("mic", v) }
                }
                Setting {
                    title: "Mute microphone"
                    Toggle { enabled: win.d.mic !== null; on: win.d.micMuted === true; onFlipped: v => sys.set("micMute", v) }
                }
            }
        }
    }

    Component {
        id: networkPage
        ColumnLayout {
            spacing: 10
            Heading { text: "CONNECTIONS" }
            Card {
                Repeater {
                    model: win.d.devices || []
                    delegate: Setting {
                        id: device
                        required property var modelData
                        title: modelData.kind + (modelData.connection ? "  ·  " + modelData.connection : "")
                        about: modelData.connected ? "Connected" + (modelData.address ? " at " + modelData.address : "") : "Not connected"
                        Rectangle { width: 10; height: 10; radius: 5; color: device.modelData.connected ? "#34d399" : "#55ffffff" }
                    }
                }
                Label2 { visible: (win.d.devices || []).length === 0; text: "No network adapters found"; color: win.muted; Layout.margins: 10 }
            }
            Heading { text: "WIRELESS" }
            Card {
                Setting {
                    readonly property var radio: win.d.wifi || ({present: false, on: false})
                    title: "Wi-Fi"; about: radio.present ? "" : "No Wi-Fi adapter found"
                    Toggle { enabled: parent.radio.present; opacity: enabled ? 1 : 0.4; on: parent.radio.on; onFlipped: v => sys.set("wifi", v) }
                }
                Setting {
                    readonly property var radio: win.d.bluetooth || ({present: false, on: false})
                    title: "Bluetooth"; about: radio.present ? "" : "No Bluetooth adapter found"
                    Toggle { enabled: parent.radio.present; opacity: enabled ? 1 : 0.4; on: parent.radio.on; onFlipped: v => sys.set("bluetooth", v) }
                }
            }
        }
    }

    Component {
        id: clockPage
        ColumnLayout {
            id: clockBox
            spacing: 10
            property date now: new Date()
            Timer { interval: 1000; repeat: true; running: true; onTriggered: clockBox.now = new Date() }

            readonly property string timeText: {
                const seconds = win.d.seconds ? ":ss" : ""
                const regional = Qt.locale().timeFormat(Locale.ShortFormat).toLowerCase().indexOf("ap") >= 0
                const twelve = win.d.clock24 === 0 || (win.d.clock24 === 1 && regional)
                return Qt.formatDateTime(now, twelve ? "h:mm" + seconds + " AP" : "HH:mm" + seconds)
            }
            readonly property string dateText: win.d.showDate ? Qt.locale().toString(now, win.d.dateFormat || "dddd d MMMM") : ""

            Card {
                Label2 {
                    Layout.fillWidth: true
                    Layout.margins: 18
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: !clockBox.dateText ? clockBox.timeText
                        : win.d.dateFirst ? clockBox.dateText + "   " + clockBox.timeText : clockBox.timeText + "   " + clockBox.dateText
                    font.pointSize: (win.d.textSize || 11) + 6
                    font.weight: Font.DemiBold
                }
            }
            Label2 {
                visible: win.d.present === false
                text: "The KalOS Clock is not on the top bar, so these options have nothing to change."
                color: "#ff8a8e"; Layout.leftMargin: 6
            }

            Heading { text: "TIME" }
            Card {
                Setting {
                    title: "Format"
                    Segmented {
                        options: [{name: "12-hour", value: 0}, {name: "Automatic", value: 1}, {name: "24-hour", value: 2}]
                        value: win.d.clock24
                        onPicked: v => sys.set("clock24", v)
                    }
                }
                Setting {
                    title: "Show seconds"
                    Toggle { on: win.d.seconds === true; onFlipped: v => sys.set("seconds", v) }
                }
                Setting {
                    title: "Text size"
                    Segmented {
                        options: [{name: "Small", value: 10}, {name: "Normal", value: 11}, {name: "Large", value: 13}]
                        value: win.d.textSize
                        onPicked: v => sys.set("textSize", v)
                    }
                }
            }
            Heading { text: "DATE" }
            Card {
                Setting {
                    title: "Show date"
                    Toggle { on: win.d.showDate === true; onFlipped: v => sys.set("showDate", v) }
                }
                Setting {
                    title: "Position"
                    Segmented {
                        enabled: win.d.showDate === true
                        opacity: enabled ? 1 : 0.4
                        options: [{name: "Before time", value: true}, {name: "After time", value: false}]
                        value: win.d.dateFirst
                        onPicked: v => sys.set("dateFirst", v)
                    }
                }
            }
            Card {
                Repeater {
                    model: ["dddd d MMMM", "ddd d MMM", "d MMMM yyyy", "dd/MM/yyyy", "yyyy-MM-dd"]
                    delegate: Option {
                        required property string modelData
                        enabled: win.d.showDate === true
                        opacity: enabled ? 1 : 0.4
                        text: Qt.locale().toString(clockBox.now, modelData)
                        chosen: win.d.dateFormat === modelData
                        onClicked: sys.set("dateFormat", modelData)
                    }
                }
            }
            Heading { text: "CALENDAR" }
            Card {
                Setting {
                    title: "Week numbers"; about: "In the calendar that opens from the clock"
                    Toggle { on: win.d.weekNumbers === true; onFlipped: v => sys.set("weekNumbers", v) }
                }
            }
        }
    }

    Component {
        id: powerPage
        ColumnLayout {
            id: powerBox
            spacing: 10
            readonly property var minutes: [{name: "Never", value: 0}, {name: "5 min", value: 5}, {name: "10 min", value: 10},
                                            {name: "15 min", value: 15}, {name: "30 min", value: 30}]
            Heading { text: "SCREEN" }
            Card {
                Setting {
                    title: "Turn screen off"; about: "After this long without input"
                    Segmented { options: powerBox.minutes; value: win.d.screenOff; onPicked: v => sys.set("screenOff", v) }
                }
            }
            Heading { text: "LOCK SCREEN" }
            Card {
                Setting {
                    title: "Lock automatically"; about: "“Never” leaves the computer open to anyone nearby"
                    Segmented { options: powerBox.minutes; value: win.d.lockAfter; onPicked: v => sys.set("lockAfter", v) }
                }
                Setting {
                    title: "Lock after sleep"
                    Toggle { on: win.d.lockOnWake === true; onFlipped: v => sys.set("lockOnWake", v) }
                }
            }
        }
    }

    Component {
        id: keyboardPage
        ColumnLayout {
            spacing: 10
            Heading { text: "LAYOUT" }
            Card {
                Repeater {
                    model: win.d.layouts || []
                    delegate: Option {
                        required property var modelData
                        text: modelData.label
                        chosen: win.d.layout === modelData.id
                        onClicked: sys.set("layout", modelData.id)
                    }
                }
            }
            Card {
                Setting {
                    title: "Try it"; about: "Type here to check your layout"
                    TextField {
                        implicitWidth: 240; implicitHeight: 34; color: win.ink; leftPadding: 10
                        background: Rectangle { radius: 10; color: "#12ffffff"; border.color: parent.activeFocus ? win.accent : "transparent" }
                    }
                }
            }
        }
    }

    Component {
        id: aboutPage
        ColumnLayout {
            spacing: 10
            Card {
                RowLayout {
                    Layout.margins: 14
                    spacing: 16
                    Image { source: "file:///usr/share/icons/hicolor/scalable/apps/kalos.svg"; sourceSize: Qt.size(64, 64) }
                    ColumnLayout {
                        spacing: 2
                        Label2 { text: "KalOS"; font.pixelSize: 22; font.weight: Font.DemiBold }
                        Label2 { text: "Settings " + sys.appVersion; color: win.muted; font.pixelSize: 11 }
                    }
                }
            }
            Heading { text: "SOFTWARE" }
            Facts { items: win.d.software || [] }
            Heading { text: "THIS COMPUTER" }
            Facts { items: win.d.hardware || [] }
        }
    }

    Component {
        id: updatesPage
        ColumnLayout {
            id: updates
            spacing: 10
            readonly property var release: upd.info.update || null
            property bool details: false

            Card {
                ColumnLayout {
                    Layout.margins: 14
                    spacing: 12
                    RowLayout {
                        spacing: 16
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            Label2 {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                font.pixelSize: 18
                                font.weight: Font.DemiBold
                                text: upd.live ? "This is the live system"
                                    : upd.busy ? "Downloading the update"
                                    : upd.done ? "Restart to install the update"
                                    : upd.checking || !upd.info.checked ? "Checking for updates…"
                                    : updates.release ? "KalOS " + updates.release.version + " is ready"
                                    : upd.info.problem ? "Could not check for updates" : "KalOS is up to date"
                            }
                            Label2 {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                color: win.muted
                                text: upd.live ? "Updates are for installed copies of KalOS. Install it to receive them."
                                    : upd.busy ? "You can keep using the computer. Stay connected to the internet."
                                    : upd.done ? "Save your work first. The computer shows an updating screen and may restart more than once."
                                    : upd.info.problem ? upd.info.problem
                                    : "You have version " + upd.info.version + (upd.info.snapshot ? ", with packages of " + upd.info.snapshot : "") + "."
                            }
                        }
                        Button2 {
                            visible: upd.done
                            text: "Restart now"
                            onClicked: upd.restart()
                        }
                        Button2 {
                            visible: !upd.live && !upd.busy && !upd.done && updates.release !== null
                            primary: true
                            text: upd.error.title ? "Try again" : "Download update"
                            onClicked: upd.install()
                        }
                        Button2 {
                            visible: !upd.live && !upd.busy && !upd.done && updates.release === null
                            enabled: !upd.checking
                            text: "Check again"
                            onClicked: upd.check()
                        }
                    }
                    ColumnLayout {
                        visible: upd.busy
                        Layout.fillWidth: true
                        spacing: 6
                        RowLayout {
                            Label2 { text: upd.stage; color: win.muted; Layout.fillWidth: true; elide: Text.ElideRight }
                            Label2 { text: Math.round(updateBar.shown) + "%"; font.weight: Font.DemiBold }
                        }
                        SmoothBar {
                            id: updateBar
                            Layout.fillWidth: true
                            implicitHeight: 8
                            value: upd.percent
                            active: upd.busy
                        }
                    }
                }
            }

            Card {
                visible: upd.error.title !== undefined
                ColumnLayout {
                    Layout.margins: 14
                    spacing: 4
                    Label2 { text: upd.error.title || ""; color: "#ff8a8e"; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Label2 { text: upd.error.text || ""; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Label2 { visible: text !== ""; text: upd.error.why || ""; color: win.muted; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.Wrap }
                }
            }

            Heading { visible: updates.release !== null; text: "WHAT IS NEW" }
            Card {
                visible: updates.release !== null
                Label2 {
                    Layout.fillWidth: true
                    Layout.margins: 14
                    wrapMode: Text.Wrap
                    text: updates.release ? updates.release.notes || "No notes were written for this version." : ""
                }
            }

            Button2 {
                visible: upd.log !== ""
                text: updates.details ? "Hide details" : "Show details"
                onClicked: updates.details = !updates.details
            }
            Card {
                visible: updates.details && upd.log !== ""
                Label2 {
                    Layout.fillWidth: true
                    Layout.margins: 12
                    wrapMode: Text.WrapAnywhere
                    font.family: "monospace"
                    font.pixelSize: 10
                    color: win.muted
                    text: upd.log.slice(-4000)
                }
            }
        }
    }

    // ------------------------------------------------------------------ window

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 232
            color: "#1b1d2a"

            ColumnLayout {
                anchors { fill: parent; margins: 12 }
                spacing: 3

                TextField {
                    id: search
                    Layout.fillWidth: true
                    Layout.bottomMargin: 10
                    implicitHeight: 36
                    leftPadding: 14
                    color: win.ink
                    placeholderText: "Search settings"
                    placeholderTextColor: win.muted
                    selectionColor: win.accent
                    background: Rectangle { radius: 18; color: "#12ffffff"; border.color: search.activeFocus ? win.accent : "transparent" }
                    onAccepted: { const first = win.sidebar.find(e => !e.header); if (first) sys.open(first.id) }
                    Keys.onEscapePressed: clear()
                }

                Flickable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentHeight: list.implicitHeight
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    ColumnLayout {
                        id: list
                        width: parent.width
                        spacing: 3
                Repeater {
                    id: nav
                    model: win.sidebar
                    delegate: AbstractButton {
                        id: item
                        required property var modelData
                        readonly property bool header: modelData.header === true
                        readonly property bool chosen: !header && sys.page === modelData.id
                        Layout.fillWidth: true
                        Layout.topMargin: header ? 6 : 0
                        implicitHeight: header ? 30 : 34
                        Accessible.name: modelData.name
                        onClicked: header ? win.flip(modelData.name) : sys.open(modelData.id)
                        Keys.onReturnPressed: clicked()
                        background: Rectangle {
                            radius: 11
                            color: item.chosen ? Qt.alpha(win.accent, 0.22) : item.hovered ? "#10ffffff" : "transparent"
                            border.width: item.visualFocus ? 2 : 0
                            border.color: "white"
                        }
                        contentItem: RowLayout {
                            spacing: 11
                            Label2 {
                                visible: item.header
                                Layout.leftMargin: 8
                                Layout.fillWidth: true
                                text: item.header ? item.modelData.name.toUpperCase() : ""
                                color: win.muted
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                            }
                            Label2 {
                                visible: item.header
                                Layout.rightMargin: 10
                                text: item.modelData.open ? "▾" : "▸"
                                color: win.muted
                            }
                            Rectangle {
                                visible: !item.header
                                Layout.leftMargin: 14
                                width: 24; height: 24; radius: 7
                                color: item.header ? "transparent" : item.modelData.tint
                                Image {
                                    anchors.centerIn: parent
                                    source: item.header ? "" : "icons/" + item.modelData.id + ".svg"
                                    sourceSize: Qt.size(16, 16)
                                }
                            }
                            Label2 { visible: !item.header; text: item.modelData.name; Layout.fillWidth: true; elide: Text.ElideRight }
                        }
                    }
                }
                Label2 { visible: nav.count === 0; text: "Nothing matches"; color: win.muted; Layout.margins: 8 }
                    }
                }
            }
        }

        Flickable {
            id: scroller
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: width
            contentHeight: body.implicitHeight + 48
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            ColumnLayout {
                id: body
                width: Math.min(scroller.width - 48, 720)
                x: (scroller.width - width) / 2
                y: 22
                spacing: 12

                ColumnLayout {
                    spacing: 2
                    Layout.leftMargin: 6
                    Label2 { text: win.current.name; font.pixelSize: 24; font.weight: Font.DemiBold }
                    Label2 { text: win.current.about; color: win.muted }
                }

                Loader {
                    Layout.fillWidth: true
                    sourceComponent: sys.page in win.pageViews ? win.pageViews[sys.page] : null
                    visible: sys.page in win.pageViews  // an empty Loader would keep the last page's height
                    onSourceComponentChanged: scroller.contentY = 0
                }

                Label2 {
                    visible: sys.message !== ""
                    text: sys.message
                    color: "#b9aeff"
                    Layout.leftMargin: 6
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                }

                Repeater {
                    model: win.d.sections || []
                    delegate: ColumnLayout {
                        id: block
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 10
                        Heading { visible: text !== ""; text: block.modelData.title }
                        Card {
                            Repeater {
                                model: block.modelData.rows
                                delegate: DataRow {
                                    required property var modelData
                                    row: modelData
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Escape undoes a screen change even if the pointer is no help.
    Shortcut { sequence: "Escape"; enabled: sys.secondsLeft > 0; onActivated: sys.revertScreen() }

    // A new screen setting must be confirmed, in case the picture is unusable.
    Popup {
        anchors.centerIn: Overlay.overlay
        visible: sys.secondsLeft > 0
        modal: true
        closePolicy: Popup.NoAutoClose
        width: 360
        padding: 22
        background: Rectangle { radius: 18; color: "#1e2030"; border.color: "#33ffffff" }
        contentItem: ColumnLayout {
            spacing: 12
            Label2 { text: "Keep this screen setting?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label2 { text: "Going back in " + sys.secondsLeft + " seconds."; color: win.muted }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Button2 { text: "Go back"; onClicked: sys.revertScreen() }
                Button2 { text: "Keep"; primary: true; onClicked: sys.keepScreen() }
            }
        }
    }
}
