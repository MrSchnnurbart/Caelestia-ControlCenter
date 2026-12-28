import QtQuick
import QtQuick.Layouts
import "../core"
import "../components"

Flickable {
    id: root

    signal navigateTo(int pageIndex)

    contentWidth: width
    contentHeight: col.implicitHeight + 24
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    ColumnLayout {
        id: col
        width: root.width
        spacing: 16

        // Header
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: I18n.t("dash.title")
                    font.family: Theme.fontSans
                    font.pixelSize: 26
                    font.weight: Font.Bold
                    color: Theme.m3onSurface
                }
                Text {
                    text: Backend.telemetry.system.product_name + " · " + I18n.t("dash.subtitle")
                    font.family: Theme.fontSans
                    font.pixelSize: 13
                    color: Theme.m3onSurfaceVariant
                }
            }

            // Live Daemon status pill
            Rectangle {
                height: 32
                width: statusRow.implicitWidth + 22
                radius: Theme.rFull
                color: Backend.daemonConnected ? Theme.successContainer : Theme.warningContainer
                RowLayout {
                    id: statusRow
                    anchors.centerIn: parent
                    spacing: 6
                    Rectangle {
                        width: 8; height: 8; radius: 4
                        color: Backend.daemonConnected ? Theme.success : Theme.warning
                    }
                    Text {
                        text: Backend.daemonConnected ? I18n.t("common.daemon_on") : I18n.t("common.daemon_off")
                        font.family: Theme.fontSans
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        color: Backend.daemonConnected ? Theme.m3onSuccessContainer : Theme.m3onSurface
                    }
                }
            }
        }

        // Git Update available banner
        M3Card {
            visible: Backend.updateInfo.update_available === true
            Layout.fillWidth: true
            implicitHeight: updRow.implicitHeight + 24
            color: Theme.primaryContainer
            border.color: Theme.primary

            RowLayout {
                id: updRow
                anchors.fill: parent
                anchors.margins: 14
                spacing: 12

                MaterialIcon { icon: "system_update_alt"; iconSize: 24; color: Theme.m3onPrimaryContainer }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: I18n.t("dash.update_banner") + " — v" + Backend.updateInfo.remote_version + " (+" + Backend.updateInfo.behind + " commits)"
                        font.family: Theme.fontSans
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        color: Theme.m3onPrimaryContainer
                    }
                    Text {
                        text: Backend.updateInfo.changelog && Backend.updateInfo.changelog.length > 0 ? Backend.updateInfo.changelog[0].subject : ""
                        font.family: Theme.fontSans
                        font.pixelSize: 12
                        color: Qt.alpha(Theme.m3onPrimaryContainer, 0.85)
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
                M3Button {
                    text: I18n.t("dash.update_now")
                    icon: "download"
                    variant: "filled"
                    enabled: !Backend.busy
                    onClicked: Backend.applyUpdate()
                }
            }
        }

        // Telemetry Cards Grid (2x2)
        GridLayout {
            Layout.fillWidth: true
            columns: 2
            rowSpacing: 14
            columnSpacing: 14

            // Card 1: CPU Temp & Load
            M3Card {
                Layout.fillWidth: true
                Layout.preferredHeight: 148
                elevation: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        MaterialIcon { icon: "memory"; iconSize: 22; color: Theme.primary; filled: true }
                        Text {
                            text: I18n.t("dash.cpu_temp")
                            font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                            color: Theme.m3onSurfaceVariant
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: Math.round(Backend.telemetry.system.cpu_usage_pct || 0) + "% CPU"
                            font.family: Theme.fontMono; font.pixelSize: 12
                            color: Theme.secondary
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: (Backend.telemetry.temps.cpu !== null && Backend.telemetry.temps.cpu !== undefined)
                                  ? (Math.round(Backend.telemetry.temps.cpu) + "°C") : "--°C"
                            font.family: Theme.fontSans; font.pixelSize: 36; font.weight: Font.Bold
                            color: (Backend.telemetry.temps.cpu || 0) >= 85 ? Theme.error : Theme.m3onSurface
                        }
                        Item { Layout.fillWidth: true }
                        ColumnLayout {
                            spacing: 2
                            Text {
                                text: "NVMe: " + (Backend.telemetry.temps.nvme !== null ? Math.round(Backend.telemetry.temps.nvme) + "°C" : "--")
                                font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                            }
                            Text {
                                text: "RAM: " + (Backend.telemetry.temps.ram !== null ? Math.round(Backend.telemetry.temps.ram) + "°C" : "--")
                                font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                            }
                        }
                    }

                    // Load bar
                    Rectangle {
                        Layout.fillWidth: true; height: 8; radius: 4
                        color: Theme.surfaceContainerHighest
                        Rectangle {
                            width: parent.width * Math.min(1, (Backend.telemetry.temps.cpu || 0) / 100.0)
                            height: parent.height; radius: 4
                            color: (Backend.telemetry.temps.cpu || 0) >= 85 ? Theme.error : Theme.primary
                            Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                        }
                    }
                }
            }

            // Card 2: Fans RPM
            M3Card {
                Layout.fillWidth: true
                Layout.preferredHeight: 148
                elevation: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        MaterialIcon { icon: "mode_fan"; iconSize: 22; color: Theme.primary; filled: true }
                        Text {
                            text: I18n.t("dash.fans")
                            font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                            color: Theme.m3onSurfaceVariant
                        }
                        Item { Layout.fillWidth: true }
                        Rectangle {
                            height: 22; width: profLbl.implicitWidth + 16; radius: 11
                            color: Theme.secondaryContainer
                            Text {
                                id: profLbl
                                anchors.centerIn: parent
                                text: (Backend.state.active_profile || "auto").toUpperCase()
                                font.family: Theme.fontMono; font.pixelSize: 10; font.weight: Font.Bold
                                color: Theme.m3onSecondaryContainer
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 24
                        ColumnLayout {
                            spacing: 2
                            Text { text: "CPU FAN"; font.family: Theme.fontMono; font.pixelSize: 10; color: Theme.m3onSurfaceVariant }
                            Text {
                                text: (Backend.telemetry.fans.cpu_rpm || 0) + " RPM"
                                font.family: Theme.fontSans; font.pixelSize: 24; font.weight: Font.Bold
                                color: Theme.m3onSurface
                            }
                        }
                        ColumnLayout {
                            spacing: 2
                            Text { text: "GPU FAN"; font.family: Theme.fontMono; font.pixelSize: 10; color: Theme.m3onSurfaceVariant }
                            Text {
                                text: (Backend.telemetry.fans.gpu_rpm || 0) + " RPM"
                                font.family: Theme.fontSans; font.pixelSize: 24; font.weight: Font.Bold
                                color: Theme.m3onSurface
                            }
                        }
                    }

                    Text {
                        text: "ACPI: " + (Backend.telemetry.fans.platform_profile || "balanced")
                              + (Backend.telemetry.fans.curves && Backend.telemetry.fans.curves.cpu_enabled ? " · Courbe custom active" : " · Courbe firmware auto")
                        font.family: Theme.fontSans; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                    }
                }
            }

            // Card 3: Battery
            M3Card {
                Layout.fillWidth: true
                Layout.preferredHeight: 136
                elevation: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        MaterialIcon {
                            icon: Backend.telemetry.battery.status === "Charging" ? "battery_charging_full" : "battery_5_bar"
                            iconSize: 22; color: Theme.primary; filled: true
                        }
                        Text {
                            text: I18n.t("dash.battery")
                            font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                            color: Theme.m3onSurfaceVariant
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: Backend.telemetry.battery.status + " · " + Number(Backend.telemetry.battery.power_w || 0).toFixed(1) + " W"
                            font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.secondary
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: (Backend.telemetry.battery.capacity || 0) + "%"
                            font.family: Theme.fontSans; font.pixelSize: 32; font.weight: Font.Bold
                            color: Theme.m3onSurface
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: I18n.t("dash.battery_limit") + ": " + (Backend.telemetry.battery.charge_limit || 100) + "%"
                            font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true; height: 8; radius: 4
                        color: Theme.surfaceContainerHighest
                        Rectangle {
                            width: parent.width * Math.min(1, (Backend.telemetry.battery.capacity || 0) / 100.0)
                            height: parent.height; radius: 4
                            color: (Backend.telemetry.battery.capacity || 0) < 20 ? Theme.error : Theme.success
                            Behavior on width { NumberAnimation { duration: 400 } }
                        }
                    }
                }
            }

            // Card 4: RAM & System
            M3Card {
                Layout.fillWidth: true
                Layout.preferredHeight: 136
                elevation: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        MaterialIcon { icon: "developer_board"; iconSize: 22; color: Theme.primary; filled: true }
                        Text {
                            text: I18n.t("dash.memory")
                            font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                            color: Theme.m3onSurfaceVariant
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: Math.round(Backend.telemetry.system.memory.usage_pct || 0) + "%"
                            font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.secondary
                        }
                    }

                    Text {
                        text: ((Backend.telemetry.system.memory.used_mb || 0) / 1024).toFixed(1)
                              + " / "
                              + ((Backend.telemetry.system.memory.total_mb || 1) / 1024).toFixed(1) + " Go"
                        font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                        color: Theme.m3onSurface
                    }

                    Text {
                        text: "Kernel " + (Backend.telemetry.system.kernel || "") + " · " + I18n.t("common.theme_synced") + " (" + Theme.schemeName + ")"
                        font.family: Theme.fontSans; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
            }
        }

        // Quick Controls Section
        M3Card {
            Layout.fillWidth: true
            implicitHeight: qcCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: qcCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 14

                Text {
                    text: I18n.t("dash.quick_controls")
                    font.family: Theme.fontSans; font.pixelSize: 16; font.weight: Font.DemiBold
                    color: Theme.m3onSurface
                }

                // Quick Fan Profiles
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        text: I18n.t("dash.active_profile")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                        Layout.preferredWidth: 165
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: Backend.profiles
                            M3Chip {
                                required property var modelData
                                text: modelData.name
                                icon: modelData.id === "performance" ? "bolt" : (modelData.id === "quiet" ? "eco" : (modelData.id === "auto" ? "auto_awesome" : "tune"))
                                selected: Backend.state.active_profile === modelData.id
                                onClicked: Backend.setFanProfile(modelData.id)
                            }
                        }
                    }
                }

                // Quick Keyboard Brightness
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Text {
                        text: I18n.t("dash.kbd_brightness")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                        Layout.preferredWidth: 165
                    }
                    M3Slider {
                        Layout.fillWidth: true
                        from: 0; to: 3; stepSize: 1
                        value: Backend.telemetry.kbd.brightness || 0
                        onCommitted: v => Backend.applyRgb({ brightness: Math.round(v) })
                    }
                    Text {
                        text: Math.round(Backend.telemetry.kbd.brightness || 0) + " / 3"
                        font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.m3onSurface
                        Layout.preferredWidth: 42
                        horizontalAlignment: Text.AlignRight
                    }
                }

                // Quick Battery Limit & Overdrive
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Text {
                        text: I18n.t("dash.battery_limit")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                        Layout.preferredWidth: 165
                    }
                    M3Chip { text: "60%"; selected: Backend.telemetry.battery.charge_limit === 60; onClicked: Backend.setBatteryLimit(60) }
                    M3Chip { text: "80%"; selected: Backend.telemetry.battery.charge_limit === 80; onClicked: Backend.setBatteryLimit(80) }
                    M3Chip { text: "100%"; selected: Backend.telemetry.battery.charge_limit === 100; onClicked: Backend.setBatteryLimit(100) }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: I18n.t("dash.panel_overdrive")
                        font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                    }
                    M3Switch {
                        checked: !!Backend.telemetry.display.panel_overdrive
                        onToggled: v => Backend.setPanelOverdrive(v)
                    }
                }
            }
        }
    }
}
