import QtQuick
import QtQuick.Layouts
import "../core"
import "../components"

Flickable {
    id: root

    contentWidth: width
    contentHeight: col.implicitHeight + 24
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    readonly property var hwModes: [
        { id: "static", icon: "light_mode" },
        { id: "breathing", icon: "air" },
        { id: "color_cycle", icon: "autorenew" },
        { id: "strobe", icon: "flash_on" }
    ]

    readonly property var swModes: [
        { id: "caelestia_sync", icon: "palette" },
        { id: "temp_reactive", icon: "thermostat" },
        { id: "rainbow_smooth", icon: "looks" }
    ]

    property string previewColor: Backend.state.rgb.mode === "caelestia_sync" ? Theme.primaryHex() : (Backend.state.rgb.color || "#f3b6c7")

    ColumnLayout {
        id: col
        width: root.width
        spacing: 16

        // Header
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                text: I18n.t("rgb.title")
                font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                color: Theme.m3onSurface
            }
            Text {
                text: I18n.t("rgb.subtitle")
                font.family: Theme.fontSans; font.pixelSize: 13
                color: Theme.m3onSurfaceVariant
            }
        }

        // Visual ASUS TUF Keyboard Glow Preview + Brightness
        M3Card {
            Layout.fillWidth: true
            implicitHeight: prevCol.implicitHeight + 32
            elevation: 1

            ColumnLayout {
                id: prevCol
                anchors.fill: parent
                anchors.margins: 16
                spacing: 14

                // Stylized TUF Keyboard preview bar
                Rectangle {
                    Layout.fillWidth: true
                    height: 82
                    radius: Theme.rMedium
                    color: Theme.surfaceContainerLowest
                    border.width: 1.5
                    border.color: Qt.alpha(root.previewColor, Math.max(0.15, (Backend.telemetry.kbd.brightness || 0) / 3.0))

                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 10
                        radius: 10
                        color: "transparent"

                        GridLayout {
                            anchors.fill: parent
                            columns: 14
                            rowSpacing: 4
                            columnSpacing: 4
                            Repeater {
                                model: 42
                                Rectangle {
                                    required property int index
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 4
                                    color: Theme.surfaceContainerHigh
                                    border.width: 1
                                    border.color: {
                                        const b = (Backend.telemetry.kbd.brightness || 0) / 3.0;
                                        if (b <= 0.01) return Qt.alpha(Theme.outlineVariant, 0.3);
                                        if (Backend.state.rgb.mode === "rainbow_smooth" || Backend.state.rgb.mode === "color_cycle")
                                            return Qt.alpha(Qt.hsva((index % 14) / 14.0, 0.85, 1.0, 1.0), 0.35 + 0.65 * b);
                                        return Qt.alpha(root.previewColor, 0.25 + 0.75 * b);
                                    }
                                    Behavior on border.color { ColorAnimation { duration: 250 } }
                                }
                            }
                        }
                    }
                }

                // Brightness slider
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    MaterialIcon { icon: "brightness_6"; iconSize: 20; color: Theme.primary }
                    Text {
                        text: I18n.t("rgb.brightness")
                        font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                        color: Theme.m3onSurface
                    }
                    M3Slider {
                        Layout.fillWidth: true
                        from: 0; to: 3; stepSize: 1
                        value: Backend.telemetry.kbd.brightness || 0
                        onCommitted: v => Backend.applyRgb({ brightness: Math.round(v) })
                    }
                    Text {
                        text: Math.round(Backend.telemetry.kbd.brightness || 0) + " / 3"
                        font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.primary
                        Layout.preferredWidth: 38
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }
        }

        // Effects Selection Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: fxCol.implicitHeight + 32
            elevation: 1

            ColumnLayout {
                id: fxCol
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                Text {
                    text: I18n.t("rgb.hw_modes")
                    font.family: Theme.fontSans; font.pixelSize: 14; font.weight: Font.DemiBold
                    color: Theme.m3onSurface
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: root.hwModes
                        M3Chip {
                            required property var modelData
                            text: I18n.t("rgb.mode." + modelData.id)
                            icon: modelData.icon
                            selected: Backend.state.rgb.mode === modelData.id
                            onClicked: Backend.applyRgb({ mode: modelData.id })
                        }
                    }
                }

                Text {
                    text: I18n.t("rgb.sw_modes")
                    font.family: Theme.fontSans; font.pixelSize: 14; font.weight: Font.DemiBold
                    color: Theme.m3onSurface
                    Layout.topMargin: 4
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: root.swModes
                        M3Chip {
                            required property var modelData
                            text: I18n.t("rgb.mode." + modelData.id)
                            icon: modelData.icon
                            selected: Backend.state.rgb.mode === modelData.id
                            onClicked: Backend.applyRgb({ mode: modelData.id })
                        }
                    }
                }

                // Speed selector
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Layout.topMargin: 4
                    Text {
                        text: I18n.t("rgb.speed")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                    }
                    M3Chip { text: I18n.t("rgb.speed.slow"); selected: Backend.state.rgb.speed === "slow"; onClicked: Backend.applyRgb({ speed: "slow" }) }
                    M3Chip { text: I18n.t("rgb.speed.medium"); selected: Backend.state.rgb.speed === "medium"; onClicked: Backend.applyRgb({ speed: "medium" }) }
                    M3Chip { text: I18n.t("rgb.speed.fast"); selected: Backend.state.rgb.speed === "fast"; onClicked: Backend.applyRgb({ speed: "fast" }) }
                    Item { Layout.fillWidth: true }
                    M3Button {
                        text: I18n.t("rgb.save_nvram")
                        icon: "save"
                        variant: "tonal"
                        horizontalPadding: 14
                        verticalPadding: 6
                        onClicked: Backend.applyRgb({ mode: Backend.state.rgb.mode, color: picker.hexColor, persist_nvram: true })
                    }
                }
            }
        }

        // Color Picker Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: pickerCol.implicitHeight + 32
            elevation: 1

            ColumnLayout {
                id: pickerCol
                anchors.fill: parent
                anchors.margins: 16
                spacing: 10

                Text {
                    text: I18n.t("rgb.color_picker")
                    font.family: Theme.fontSans; font.pixelSize: 14; font.weight: Font.DemiBold
                    color: Theme.m3onSurface
                }

                ColorWheelPicker {
                    id: picker
                    Layout.fillWidth: true
                    hexColor: Backend.state.rgb.color || "#f3b6c7"
                    onColorPicked: hex => {
                        root.previewColor = hex;
                        const mode = (Backend.state.rgb.mode === "caelestia_sync" || Backend.state.rgb.mode === "temp_reactive" || Backend.state.rgb.mode === "rainbow_smooth")
                                     ? "static" : Backend.state.rgb.mode;
                        Backend.applyRgb({ mode: mode, color: hex });
                    }
                }
            }
        }

        // Power states (Boot / Awake / Sleep / Shutdown)
        M3Card {
            Layout.fillWidth: true
            implicitHeight: psCol.implicitHeight + 32
            elevation: 1

            ColumnLayout {
                id: psCol
                anchors.fill: parent
                anchors.margins: 16
                spacing: 10

                Text {
                    text: I18n.t("rgb.power_states")
                    font.family: Theme.fontSans; font.pixelSize: 14; font.weight: Font.DemiBold
                    color: Theme.m3onSurface
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 20

                    Repeater {
                        model: ["boot", "awake", "sleep", "shutdown"]
                        RowLayout {
                            required property string modelData
                            spacing: 8
                            Text {
                                text: I18n.t("rgb.state." + modelData)
                                font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurface
                            }
                            M3Switch {
                                checked: !!(Backend.state.rgb.power_state && Backend.state.rgb.power_state[modelData])
                                onToggled: val => {
                                    const ps = JSON.parse(JSON.stringify(Backend.state.rgb.power_state || {}));
                                    ps[modelData] = val;
                                    Backend.applyRgb({ power_state: ps });
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
