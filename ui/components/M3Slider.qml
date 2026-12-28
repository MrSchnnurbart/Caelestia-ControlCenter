import QtQuick
import "../core"

Item {
    id: root

    property real from: 0
    property real to: 100
    property real value: 0
    property real stepSize: 1
    property bool enabled: true

    signal moved(real newValue)
    signal committed(real newValue)

    implicitWidth: 220
    implicitHeight: 34
    opacity: enabled ? 1.0 : 0.45

    readonly property real ratio: to > from ? Math.max(0, Math.min(1, (value - from) / (to - from))) : 0

    function _updateFromX(mx) {
        const pad = 8;
        const usable = Math.max(1, width - pad * 2);
        let r = Math.max(0, Math.min(1, (mx - pad) / usable));
        let v = from + r * (to - from);
        if (stepSize > 0)
            v = Math.round((v - from) / stepSize) * stepSize + from;
        v = Math.max(from, Math.min(to, v));
        if (v !== root.value) {
            root.value = v;
            root.moved(v);
        }
    }

    // Active track (left) — Material 3 Expressive style
    Rectangle {
        x: 4
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(0, handle.x - 10)
        height: 12
        radius: 6
        color: Theme.primary
        Behavior on color { ColorAnimation { duration: Theme.animFast } }
    }

    // Inactive track (right)
    Rectangle {
        x: handle.x + handle.width + 6
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(0, parent.width - x - 4)
        height: 12
        radius: 6
        color: Theme.surfaceContainerHighest
    }

    // Expressive vertical pill handle (matches caelestia-shell StyledSlider)
    Rectangle {
        id: handle
        width: ma.pressed ? 6 : 4
        height: ma.pressed ? 30 : 26
        radius: 3
        anchors.verticalCenter: parent.verticalCenter
        x: 8 + root.ratio * Math.max(0, parent.width - 16) - width / 2
        color: Theme.primary

        Behavior on width { NumberAnimation { duration: 100 } }
        Behavior on height { NumberAnimation { duration: 100 } }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onPressed: mouse => { if (root.enabled) root._updateFromX(mouse.x); }
        onPositionChanged: mouse => { if (root.enabled && pressed) root._updateFromX(mouse.x); }
        onReleased: { if (root.enabled) root.committed(root.value); }
    }
}
