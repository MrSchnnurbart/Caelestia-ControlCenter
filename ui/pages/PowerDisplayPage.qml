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

    property int sliderLimit: Backend.telemetry.battery.charge_limit || 80

    Connections {
        target: Backend
        function onStateRefreshed() {
            if (!limitSliderHover)
                root.sliderLimit = Backend.telemetry.battery.charge_limit || 80;
        }
    }
    property bool limitSliderHover: false

    ColumnLayout {
        id: col
        width: root.width
        spacing: 16

        // Header
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                text: I18n.t("power.title")
                font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                color: Theme.m3onSurface
            }
            Text {
                text: I18n.t("power.subtitle")
                font.family: Theme.fontSans; font.pixelSize: 13
                color: Theme.m3onSurfaceVariant
            }
        }

        // Battery Care Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: batCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: batCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 14

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    MaterialIcon { icon: "battery_saver"; iconSize: 24; color: Theme.primary; filled: true }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: I18n.t("power.battery_care")
                            font.family: Theme.fontSans; font.pixelSize: 16; font.weight: Font.DemiBold
                            color: Theme.m3onSurface
                        }
                        Text {
                            text: I18n.t("power.battery_desc")
                            font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                }

                // Battery telemetry pills
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Repeater {
                        model: [
                            { icon: "battery_charging_full", label: I18n.t("dash.battery"), val: (Backend.telemetry.battery.capacity || 0) + "% · " + Backend.telemetry.battery.status },
                            { icon: "favorite", label: I18n.t("power.health"), val: Number(Backend.telemetry.battery.health_pct || 100).toFixed(1) + "%" },
                            { icon: "bolt", label: I18n.t("power.draw"), val: Number(Backend.telemetry.battery.power_w || 0).toFixed(1) + " W" },
                            { icon: "electric_bolt", label: I18n.t("power.voltage"), val: Number(Backend.telemetry.battery.voltage_v || 0).toFixed(2) + " V" }
                        ]
                        M3Card {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 68
                            elevation: 2
                            outlined: false
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 2
                                RowLayout {
                                    spacing: 6
                                    MaterialIcon { icon: modelData.icon; iconSize: 16; color: Theme.primary }
                                    Text { text: modelData.label; font.family: Theme.fontSans; font.pixelSize: 11; color: Theme.m3onSurfaceVariant }
                                }
                                Text {
                                    text: modelData.val
                                    font.family: Theme.fontMono; font.pixelSize: 14; font.weight: Font.DemiBold
                                    color: Theme.m3onSurface
                                }
                            }
                        }
                    }
                }

                // Presets 60 / 80 / 100
                Flow {
                    Layout.fillWidth: true
                    spacing: 10
                    M3Chip {
                        text: I18n.t("power.preset_60")
                        icon: "eco"
                        selected: root.sliderLimit === 60
                        onClicked: { root.sliderLimit = 60; Backend.setBatteryLimit(60); }
                    }
                    M3Chip {
                        text: I18n.t("power.preset_80")
                        icon: "verified"
                        selected: root.sliderLimit === 80
                        onClicked: { root.sliderLimit = 80; Backend.setBatteryLimit(80); }
                    }
                    M3Chip {
                        text: I18n.t("power.preset_100")
                        icon: "flight_takeoff"
                        selected: root.sliderLimit === 100
                        onClicked: { root.sliderLimit = 100; Backend.setBatteryLimit(100); }
                    }
                }

                // Custom threshold slider
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Text {
                        text: I18n.t("dash.battery_limit")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                    }
                    M3Slider {
                        Layout.fillWidth: true
                        from: 40; to: 100; stepSize: 5
                        value: root.sliderLimit
                        onMoved: v => { root.limitSliderHover = true; root.sliderLimit = Math.round(v); }
                        onCommitted: v => { root.limitSliderHover = false; Backend.setBatteryLimit(Math.round(v)); }
                    }
                    Text {
                        text: root.sliderLimit + "%"
                        font.family: Theme.fontMono; font.pixelSize: 14; font.weight: Font.Bold
                        color: Theme.primary
                        Layout.preferredWidth: 46
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }
        }

        // Display Panel Overdrive Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: dispCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: dispCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14

                    MaterialIcon { icon: "monitor"; iconSize: 28; color: Theme.primary; filled: true }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text {
                            text: I18n.t("power.display_title")
                            font.family: Theme.fontSans; font.pixelSize: 16; font.weight: Font.DemiBold
                            color: Theme.m3onSurface
                        }
                        Text {
                            text: I18n.t("power.overdrive_desc")
                            font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }

                    M3Switch {
                        enabled: !!Backend.telemetry.display.panel_overdrive_supported
                        checked: !!Backend.telemetry.display.panel_overdrive
                        onToggled: v => Backend.setPanelOverdrive(v)
                    }
                }
            }
        }
    }
}
