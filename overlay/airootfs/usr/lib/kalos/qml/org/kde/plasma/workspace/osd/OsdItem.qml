// The KalOS volume, brightness and status popup: an icon tile, what changed, and a thick bar.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: root

    // Set by Plasma.
    property int timeout: 1800
    property var osdValue
    property int osdMaxValue: 100
    property string osdAdditionalText: ""
    property string icon
    property bool showingProgress: false

    readonly property real unit: Kirigami.Units.gridUnit
    readonly property int number: showingProgress ? Math.round(Number(osdValue) || 0) : 0
    readonly property bool muted: icon.indexOf("muted") >= 0
    // Louder than 100% is amber, far louder red.
    readonly property color accent: muted ? Kirigami.Theme.disabledTextColor
        : number > 125 ? Kirigami.Theme.negativeTextColor
        : number > 100 ? Kirigami.Theme.neutralTextColor
        : Kirigami.Theme.highlightColor
    readonly property string title: {
        if (icon.indexOf("microphone") >= 0 || icon.indexOf("mic-") === 0) return muted ? "Microphone muted" : "Microphone";
        if (icon.indexOf("audio") === 0) return muted ? "Muted" : "Volume";
        if (icon.indexOf("keyboard") >= 0 && icon.indexOf("brightness") >= 0) return "Keyboard light";
        if (icon.indexOf("brightness") >= 0) return "Brightness";
        return "";
    }
    // Which screen or device, when Plasma says.
    readonly property string detail: osdAdditionalText

    implicitWidth: showingProgress ? unit * 18
        : Math.min(unit * 28, Math.max(unit * 14, message.implicitWidth + tile.width + unit * 2))
    implicitHeight: unit * 3.4

    Rectangle {
        id: tile
        anchors.left: parent.left
        anchors.leftMargin: root.unit * 0.25
        anchors.verticalCenter: parent.verticalCenter
        width: root.unit * 2.8
        height: width
        radius: root.unit * 0.75
        color: Qt.alpha(root.accent, 0.35)
        visible: glyph.valid

        Kirigami.Icon {
            id: glyph
            anchors.centerIn: parent
            width: Kirigami.Units.iconSizes.medium
            height: width
            source: root.icon + (root.icon.endsWith("-symbolic") ? "" : "-symbolic")
            fallback: root.icon
            isMask: true
            color: root.muted ? Kirigami.Theme.disabledTextColor : Kirigami.Theme.textColor
        }
    }

    Text {
        id: message
        visible: !root.showingProgress
        anchors.left: tile.visible ? tile.right : parent.left
        anchors.right: parent.right
        anchors.leftMargin: root.unit * 0.8
        anchors.rightMargin: root.unit * 0.6
        anchors.verticalCenter: parent.verticalCenter
        text: root.showingProgress ? "" : String(root.osdValue ?? "")
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: Kirigami.Theme.textColor
        font.family: Kirigami.Theme.defaultFont.family
        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
        font.weight: Font.DemiBold
    }

    ColumnLayout {
        visible: root.showingProgress
        anchors.left: tile.visible ? tile.right : parent.left
        anchors.right: parent.right
        anchors.leftMargin: root.unit * 0.8
        anchors.rightMargin: root.unit * 0.5
        anchors.verticalCenter: parent.verticalCenter
        spacing: root.unit * 0.55

        RowLayout {
            spacing: root.unit * 0.4

            Text {
                text: root.title || root.detail
                textFormat: Text.PlainText
                color: Kirigami.Theme.textColor
                font.family: Kirigami.Theme.defaultFont.family
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.1
                font.weight: Font.DemiBold
                elide: Text.ElideRight
                Layout.maximumWidth: root.unit * 9
            }
            Text {
                text: root.title ? root.detail : ""
                textFormat: Text.PlainText
                color: Kirigami.Theme.textColor
                opacity: 0.6
                font: Kirigami.Theme.smallFont
                elide: Text.ElideRight
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignBaseline
            }
            Text {
                text: root.number + "%"
                color: root.number > 100 ? root.accent : Kirigami.Theme.textColor
                font.family: Kirigami.Theme.defaultFont.family
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.35
                font.weight: Font.Bold
                font.features: { "tnum": 1 }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: root.unit * 0.5
            radius: height / 2
            color: Qt.alpha(Kirigami.Theme.textColor, 0.16)

            Rectangle {
                anchors.left: parent.left
                height: parent.height
                radius: height / 2
                width: root.number <= 0 ? 0
                    : Math.max(height, parent.width * Math.min(1, root.number / Math.max(1, root.osdMaxValue)))
                color: root.accent
                Behavior on width { SmoothedAnimation { velocity: -1; duration: 220 } }  // smooth when a key repeats
                Behavior on color { ColorAnimation { duration: 140 } }
            }
            // Where 100% sits, when the volume may go higher.
            Rectangle {
                visible: root.osdMaxValue > 100
                x: parent.width * 100 / Math.max(1, root.osdMaxValue)
                width: 2
                height: parent.height
                color: Qt.alpha(Kirigami.Theme.textColor, 0.55)
            }
        }
    }
}
