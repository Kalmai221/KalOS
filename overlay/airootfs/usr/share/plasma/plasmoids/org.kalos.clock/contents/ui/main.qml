// KalOS Clock: date and time on the top bar, a calendar when clicked.
// Its options live in KalOS Settings, so Plasma's own configuration window is hidden.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    readonly property color accent: "#7c6cff"
    readonly property var cfg: Plasmoid.configuration
    property date now: new Date()
    property date month: new Date()  // any day in the month being shown

    readonly property string timeFormat: {
        const seconds = cfg.showSeconds ? ":ss" : ""
        const regional = Qt.locale().timeFormat(Locale.ShortFormat).toLowerCase().indexOf("ap") >= 0
        const twelve = cfg.use24hFormat === 0 || (cfg.use24hFormat === 1 && regional)
        return twelve ? "h:mm" + seconds + " AP" : "HH:mm" + seconds
    }
    readonly property string timeText: Qt.formatDateTime(now, timeFormat)
    readonly property string dateText: cfg.showDate ? Qt.locale().toString(now, cfg.dateFormat) : ""

    toolTipMainText: Qt.locale().toString(now, "dddd d MMMM yyyy")
    toolTipSubText: timeText

    Timer {
        interval: 1000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    onExpandedChanged: if (root.expanded) month = new Date()

    P5Support.DataSource {
        id: shell
        engine: "executable"
        onNewData: source => disconnectSource(source)
    }
    property int launches: 0
    function openSettings() {
        launches += 1  // a unique comment makes the engine run the command again
        shell.connectSource("python /usr/lib/kalos/settings/main.py clock #" + launches)
        expanded = false
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: "Date and time settings…"
            icon.name: "configure"
            onTriggered: root.openSettings()
        }
    ]
    Component.onCompleted: {
        const stock = Plasmoid.internalAction("configure")
        if (stock) stock.visible = false
    }

    // Monday = 1 ... ISO week of a date
    function week(day) {
        const thursday = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 3 - (day.getDay() + 6) % 7)
        const first = new Date(thursday.getFullYear(), 0, 4)
        return 1 + Math.round(((thursday - first) / 86400000 - 3 + (first.getDay() + 6) % 7) / 7)
    }

    // The 42 days of the month grid
    readonly property var days: {
        const start = Qt.locale().firstDayOfWeek % 7  // 0 = Sunday
        const first = new Date(month.getFullYear(), month.getMonth(), 1)
        const back = (first.getDay() - start + 7) % 7
        const list = []
        for (let i = 0; i < 42; ++i) list.push(new Date(first.getFullYear(), first.getMonth(), 1 - back + i))
        return list
    }

    preferredRepresentation: compactRepresentation

    compactRepresentation: MouseArea {
        Layout.minimumWidth: line.implicitWidth + 20
        Layout.preferredWidth: line.implicitWidth + 20
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: root.dateText + " " + root.timeText
        Keys.onReturnPressed: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        property bool wasOpen: false
        onPressed: wasOpen = root.expanded
        onClicked: root.expanded = !wasOpen

        Rectangle {
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
            height: 26
            radius: height / 2
            color: root.expanded ? Qt.alpha(root.accent, 0.35) : parent.containsMouse ? "#2effffff" : "#16ffffff"
        }
        PC3.Label {
            id: line
            anchors.centerIn: parent
            text: !root.dateText ? root.timeText
                : root.cfg.dateFirst ? root.dateText + "   " + root.timeText : root.timeText + "   " + root.dateText
            font.family: "Inter"
            font.pointSize: root.cfg.textSize
            font.weight: Font.DemiBold
        }
    }

    component Round: Rectangle {
        id: round
        property string text
        signal activated()
        implicitWidth: Math.max(30, label.implicitWidth + 22)
        implicitHeight: 30
        radius: 15
        color: area.containsMouse ? "#26ffffff" : "#14ffffff"
        activeFocusOnTab: true
        border.color: activeFocus ? "white" : "transparent"
        Keys.onReturnPressed: activated()
        Keys.onSpacePressed: activated()
        Accessible.role: Accessible.Button
        PC3.Label { id: label; anchors.centerIn: parent; text: round.text }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: round.activated() }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: 340
        Layout.minimumWidth: 320
        Layout.preferredHeight: column.implicitHeight + 20
        Layout.minimumHeight: column.implicitHeight + 20

        function shift(by) { root.month = new Date(root.month.getFullYear(), root.month.getMonth() + by, 1) }

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
            spacing: 10

            ColumnLayout {
                spacing: 0
                Layout.leftMargin: 4
                PC3.Label { text: root.timeText; font.family: "Inter"; font.pointSize: 28; font.weight: Font.DemiBold }
                PC3.Label { text: Qt.locale().toString(root.now, "dddd d MMMM yyyy"); opacity: 0.7 }
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: calendar.implicitHeight + 24
                radius: 16
                color: "#12ffffff"

                ColumnLayout {
                    id: calendar
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                    spacing: 6

                    RowLayout {
                        PC3.Label {
                            text: Qt.locale().toString(root.month, "MMMM yyyy")
                            font.weight: Font.DemiBold
                            Layout.fillWidth: true
                        }
                        Round { text: "‹"; Accessible.name: "Previous month"; onActivated: shift(-1) }
                        Round { text: "Today"; onActivated: root.month = new Date() }
                        Round { text: "›"; Accessible.name: "Next month"; onActivated: shift(1) }
                    }

                    GridLayout {
                        columns: root.cfg.weekNumbers ? 8 : 7
                        columnSpacing: 0
                        rowSpacing: 2

                        // header row, then six weeks
                        Repeater {
                            model: (root.cfg.weekNumbers ? 8 : 7) * 7
                            delegate: Item {
                                id: cell
                                required property int index
                                readonly property int columns: root.cfg.weekNumbers ? 8 : 7
                                readonly property int row: Math.floor(index / columns)
                                readonly property int col: index % columns - (root.cfg.weekNumbers ? 1 : 0)
                                readonly property var day: row > 0 && col >= 0 ? root.days[(row - 1) * 7 + col] : null
                                readonly property bool today: day !== null && day.toDateString() === root.now.toDateString()
                                readonly property bool inMonth: day !== null && day.getMonth() === root.month.getMonth()

                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                implicitHeight: 32

                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 30
                                    height: 30
                                    radius: 15
                                    color: cell.today ? root.accent : "transparent"
                                }
                                PC3.Label {
                                    anchors.centerIn: parent
                                    text: {
                                        if (cell.row === 0)
                                            return cell.col < 0 ? "Wk" : Qt.locale().dayName(root.days[cell.col].getDay(), Locale.ShortFormat).slice(0, 2)
                                        if (cell.col < 0) return root.week(root.days[(cell.row - 1) * 7 + 3])
                                        return cell.day.getDate()
                                    }
                                    color: cell.today ? "white" : Kirigami.Theme.textColor
                                    opacity: cell.today || cell.inMonth ? 1 : cell.row === 0 || cell.col < 0 ? 0.5 : 0.3
                                    font.pointSize: cell.row === 0 || cell.col < 0 ? 8 : 10
                                    font.weight: cell.today ? Font.Bold : Font.Normal
                                }
                            }
                        }
                    }
                }
            }

            Round {
                Layout.fillWidth: true
                text: "Date and time settings"
                onActivated: root.openSettings()
            }
        }
    }
}
