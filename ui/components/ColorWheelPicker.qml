import QtQuick
import QtQuick.Layouts
import "../core"

ColumnLayout {
    id: root

    property string hexColor: "#f3b6c7"
    property real hue: 0.95
    property real sat: 0.25
    property real val: 0.95

    signal colorPicked(string hex)

    spacing: 12

    readonly property var presets: [
        "#f3b6c7", "#ff4d6d", "#ff8c42", "#ffd166",
        "#52e088", "#38bdf8", "#818cf8", "#c084fc", "#ffffff"
    ]

    function _hsvToHex(h, s, v) {
        let r = 0, g = 0, b = 0;
        const i = Math.floor(h * 6);
        const f = h * 6 - i;
        const p = v * (1 - s);
        const q = v * (1 - f * s);
        const t = v * (1 - (1 - f) * s);
        switch (i % 6) {
            case 0: r = v; g = t; b = p; break;
            case 1: r = q; g = v; b = p; break;
            case 2: r = p; g = v; b = t; break;
            case 3: r = p; g = q; b = v; break;
            case 4: r = t; g = p; b = v; break;
            case 5: r = v; g = p; b = q; break;
        }
        const toHex = n => Math.max(0, Math.min(255, Math.round(n * 255))).toString(16).padStart(2, "0");
        return "#" + toHex(r) + toHex(g) + toHex(b);
    }

    function setFromHex(hexStr) {
        const clean = (hexStr || "").trim().replace(/^#/, "");
        if (!/^[0-9a-fA-F]{6}$/.test(clean)) return;
        const r = parseInt(clean.slice(0, 2), 16) / 255.0;
        const g = parseInt(clean.slice(2, 4), 16) / 255.0;
        const b = parseInt(clean.slice(4, 6), 16) / 255.0;
        const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
        const d = mx - mn;
        let h = 0;
        if (d > 0) {
            if (mx === r) h = ((g - b) / d) % 6;
            else if (mx === g) h = (b - r) / d + 2;
            else h = (r - g) / d + 4;
            h /= 6;
            if (h < 0) h += 1;
        }
        root.hue = h;
        root.sat = mx === 0 ? 0 : d / mx;
        root.val = mx;
        root.hexColor = "#" + clean.toLowerCase();
    }

    function _commit() {
        root.hexColor = _hsvToHex(root.hue, root.sat, root.val);
        root.colorPicked(root.hexColor);
    }

    // 2D Saturation / Value square
    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 148
        radius: Theme.rMedium
        clip: true
        border.width: 1
        border.color: Theme.outlineVariant
        color: Qt.hsva(root.hue, 1.0, 1.0, 1.0)

        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#ffffffff" }
                GradientStop { position: 1.0; color: "#00ffffff" }
            }
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Vertical
                GradientStop { position: 0.0; color: "#00000000" }
                GradientStop { position: 1.0; color: "#ff000000" }
            }
        }

        Rectangle {
            width: 18
            height: 18
            radius: 9
            x: root.sat * parent.width - width / 2
            y: (1.0 - root.val) * parent.height - height / 2
            color: root.hexColor
            border.width: 2.5
            border.color: "#ffffff"
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.CrossCursor
            function pick(mx, my) {
                root.sat = Math.max(0, Math.min(1, mx / width));
                root.val = Math.max(0, Math.min(1, 1.0 - my / height));
                root.hexColor = root._hsvToHex(root.hue, root.sat, root.val);
            }
            onPressed: m => pick(m.x, m.y)
            onPositionChanged: m => { if (pressed) pick(m.x, m.y); }
            onReleased: root._commit()
        }
    }

    // Rainbow Hue bar
    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 22
        radius: 11
        border.width: 1
        border.color: Theme.outlineVariant
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.00; color: "#ff0000" }
            GradientStop { position: 0.17; color: "#ffff00" }
            GradientStop { position: 0.33; color: "#00ff00" }
            GradientStop { position: 0.50; color: "#00ffff" }
            GradientStop { position: 0.67; color: "#0000ff" }
            GradientStop { position: 0.83; color: "#ff00ff" }
            GradientStop { position: 1.00; color: "#ff0000" }
        }

        Rectangle {
            width: 10
            height: 26
            radius: 5
            anchors.verticalCenter: parent.verticalCenter
            x: Math.max(0, Math.min(parent.width - width, root.hue * parent.width - width / 2))
            color: "#ffffff"
            border.width: 2
            border.color: Theme.surface
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            function pickHue(mx) {
                root.hue = Math.max(0, Math.min(0.999, mx / width));
                root.hexColor = root._hsvToHex(root.hue, root.sat, root.val);
            }
            onPressed: m => pickHue(m.x)
            onPositionChanged: m => { if (pressed) pickHue(m.x); }
            onReleased: root._commit()
        }
    }

    // Swatches + Hex readout + Caelestia color button
    RowLayout {
        Layout.fillWidth: true
        spacing: 8

        Repeater {
            model: root.presets
            Rectangle {
                required property string modelData
                width: 24
                height: 24
                radius: 12
                color: modelData
                border.width: root.hexColor.toLowerCase() === modelData.toLowerCase() ? 2.5 : 1
                border.color: root.hexColor.toLowerCase() === modelData.toLowerCase() ? Theme.m3onSurface : Theme.outlineVariant
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.setFromHex(modelData);
                        root.colorPicked(root.hexColor);
                    }
                }
            }
        }

        Item { Layout.fillWidth: true }

        Rectangle {
            width: 88
            height: 32
            radius: Theme.rSmall
            color: Theme.surfaceContainerHighest
            border.width: 1
            border.color: Theme.outlineVariant

            TextInput {
                id: hexInput
                anchors.fill: parent
                anchors.margins: 6
                text: root.hexColor.toUpperCase()
                color: Theme.m3onSurface
                font.family: Theme.fontMono
                font.pixelSize: 12
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                selectByMouse: true
                onEditingFinished: {
                    root.setFromHex(text);
                    root.colorPicked(root.hexColor);
                }
            }
        }

        M3Button {
            text: I18n.t("rgb.use_caelestia")
            icon: "palette"
            variant: "tonal"
            horizontalPadding: 12
            verticalPadding: 6
            onClicked: {
                root.setFromHex(Theme.primaryHex());
                root.colorPicked(root.hexColor);
            }
        }
    }
}
