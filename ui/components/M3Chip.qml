import QtQuick
import QtQuick.Layouts
import "../core"

Rectangle {
    id: root

    property string text: ""
    property string icon: ""
    property bool selected: false
    property bool enabled: true

    signal clicked()

    implicitWidth: row.implicitWidth + 28
    implicitHeight: 38
    radius: Theme.rMedium
    opacity: enabled ? 1.0 : 0.45

    color: selected ? Theme.primaryContainer : Theme.surfaceContainerHigh
    border.width: selected ? 1.5 : 1
    border.color: selected ? Theme.primary : Qt.alpha(Theme.outlineVariant, 0.65)

    Behavior on color { ColorAnimation { duration: Theme.animFast } }
    Behavior on border.color { ColorAnimation { duration: Theme.animFast } }

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: selected ? Theme.m3onPrimaryContainer : Theme.m3onSurface
        opacity: ma.pressed ? 0.14 : (ma.containsMouse ? 0.08 : 0.0)
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: 7

        MaterialIcon {
            visible: root.icon.length > 0
            icon: root.icon
            iconSize: 18
            filled: root.selected
            color: root.selected ? Theme.m3onPrimaryContainer : Theme.m3onSurfaceVariant
        }

        Text {
            text: root.text
            font.family: Theme.fontSans
            font.pixelSize: 13
            font.weight: root.selected ? Font.DemiBold : Font.Medium
            color: root.selected ? Theme.m3onPrimaryContainer : Theme.m3onSurface
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (root.enabled) root.clicked()
    }
}
