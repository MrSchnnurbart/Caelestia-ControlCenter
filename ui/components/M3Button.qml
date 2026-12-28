import QtQuick
import QtQuick.Layouts
import "../core"

Rectangle {
    id: root

    property string text: ""
    property string icon: ""
    property string variant: "filled" // filled, tonal, outlined, text, danger
    property bool enabled: true
    property int horizontalPadding: 18
    property int verticalPadding: 10

    signal clicked()

    implicitWidth: contentRow.implicitWidth + horizontalPadding * 2
    implicitHeight: Math.max(40, contentRow.implicitHeight + verticalPadding * 2)
    radius: Theme.rFull
    opacity: enabled ? 1.0 : 0.45

    color: {
        if (variant === "filled") return Theme.primary;
        if (variant === "tonal") return Theme.secondaryContainer;
        if (variant === "danger") return Theme.errorContainer;
        return "transparent";
    }
    border.width: variant === "outlined" ? 1 : 0
    border.color: Theme.outline

    Behavior on color { ColorAnimation { duration: Theme.animFast } }
    Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
    scale: mouseArea.pressed && enabled ? 0.97 : 1.0

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: fgColor
        opacity: mouseArea.pressed ? 0.14 : (mouseArea.containsMouse ? 0.08 : 0.0)
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }

    readonly property color fgColor: {
        if (variant === "filled") return Theme.m3onPrimary;
        if (variant === "tonal") return Theme.m3onSecondaryContainer;
        if (variant === "danger") return Theme.m3onErrorContainer;
        return Theme.primary;
    }

    RowLayout {
        id: contentRow
        anchors.centerIn: parent
        spacing: 8

        MaterialIcon {
            visible: root.icon.length > 0
            icon: root.icon
            iconSize: 18
            color: root.fgColor
        }

        Text {
            visible: root.text.length > 0
            text: root.text
            font.family: Theme.fontSans
            font.pixelSize: 13
            font.weight: Font.Medium
            color: root.fgColor
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (root.enabled) root.clicked()
    }
}
