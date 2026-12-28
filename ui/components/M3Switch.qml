import QtQuick
import "../core"

Rectangle {
    id: root

    property bool checked: false
    property bool enabled: true

    signal toggled(bool value)

    implicitWidth: 52
    implicitHeight: 32
    radius: 16
    opacity: enabled ? 1.0 : 0.45

    color: checked ? Theme.primary : Theme.surfaceContainerHighest
    border.width: checked ? 0 : 2
    border.color: Theme.outline

    Behavior on color { ColorAnimation { duration: Theme.animFast } }

    Rectangle {
        id: thumb
        width: root.checked ? 24 : 16
        height: width
        radius: width / 2
        anchors.verticalCenter: parent.verticalCenter
        x: root.checked ? (parent.width - width - 4) : 8
        color: root.checked ? Theme.m3onPrimary : Theme.outline

        Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutBack } }
        Behavior on width { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.animFast } }

        MaterialIcon {
            anchors.centerIn: parent
            icon: root.checked ? "check" : "close"
            iconSize: root.checked ? 14 : 11
            weight: 600
            color: root.checked ? Theme.primary : Theme.surfaceContainerHighest
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: {
            if (!root.enabled) return;
            root.checked = !root.checked;
            root.toggled(root.checked);
        }
    }
}
