import QtQuick
import "../core"

Text {
    id: root

    property string icon: "tune"
    property real iconSize: 22
    property bool filled: false
    property int weight: 400

    text: icon
    font.family: Theme.fontIcons
    font.pixelSize: iconSize
    font.variableAxes: ({
        "FILL": filled ? 1 : 0,
        "wght": weight,
        "GRAD": 0,
        "opsz": Math.max(20, Math.min(48, Math.round(iconSize)))
    })
    color: Theme.m3onSurface
    verticalAlignment: Text.AlignVCenter
    horizontalAlignment: Text.AlignHCenter
    renderType: Text.NativeRendering

    Behavior on color {
        ColorAnimation { duration: Theme.animFast }
    }
}
