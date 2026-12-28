import QtQuick
import "../core"

Rectangle {
    id: root

    property int elevation: 1 // 0=low, 1=default, 2=high, 3=highest
    property bool outlined: true

    radius: Theme.rLarge
    color: {
        if (elevation === 0) return Theme.surfaceContainerLow;
        if (elevation === 2) return Theme.surfaceContainerHigh;
        if (elevation >= 3) return Theme.surfaceContainerHighest;
        return Theme.surfaceContainer;
    }
    border.width: outlined ? 1 : 0
    border.color: Qt.alpha(Theme.outlineVariant, 0.55)

    Behavior on color {
        ColorAnimation { duration: Theme.animNormal; easing.type: Easing.OutCubic }
    }
    Behavior on border.color {
        ColorAnimation { duration: Theme.animNormal }
    }
}
