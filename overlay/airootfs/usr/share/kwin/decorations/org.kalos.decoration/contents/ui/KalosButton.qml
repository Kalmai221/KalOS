// A title bar button. The pictures hold every state side by side (scripts/make-decoration.py).
import QtQuick
import org.kde.kwin.decoration

DecorationButton {
    id: button
    property string picture
    readonly property int look: !enabled ? 4 : pressed ? 2 : hovered ? 1 : decoration.client.active ? 0 : 3

    width: 28
    height: 28

    Image {
        anchors.fill: parent
        source: "file:///usr/share/aurorae/themes/KalOS/" + button.picture + ".svg"
        sourceClipRect: Qt.rect(button.look * 34, 0, 28, 28)
    }
}
