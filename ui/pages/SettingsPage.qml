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

    ColumnLayout {
        id: col
        width: root.width
        spacing: 16

        // Header
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                text: I18n.t("settings.title")
                font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                color: Theme.m3onSurface
            }
            Text {
                text: I18n.t("settings.subtitle")
                font.family: Theme.fontSans; font.pixelSize: 13
                color: Theme.m3onSurfaceVariant
            }
        }

        // Git Versioning & Auto-Updates Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: gitCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: gitCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    MaterialIcon { icon: "system_update_alt"; iconSize: 24; color: Theme.primary; filled: true }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: I18n.t("settings.updates")
                            font.family: Theme.fontSans; font.pixelSize: 16; font.weight: Font.DemiBold
                            color: Theme.m3onSurface
                        }
                        Text {
                            text: "v" + Backend.gitInfo.version + " · " + Backend.gitInfo.branch + " @ " + Backend.gitInfo.commit
                            font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.secondary
                        }
                    }

                    M3Button {
                        text: I18n.t("settings.check_now")
                        icon: "refresh"
                        variant: "tonal"
                        enabled: !Backend.busy
                        onClicked: Backend.checkUpdates(false)
                    }

                    M3Button {
                        visible: Backend.updateInfo.update_available === true
                        text: I18n.t("dash.update_now")
                        icon: "download"
                        variant: "filled"
                        enabled: !Backend.busy
                        onClicked: Backend.applyUpdate()
                    }
                }

                // Update changelog preview if available
                M3Card {
                    visible: Backend.updateInfo.update_available === true && Backend.updateInfo.changelog && Backend.updateInfo.changelog.length > 0
                    Layout.fillWidth: true
                    implicitHeight: chCol.implicitHeight + 20
                    elevation: 2
                    outlined: false
                    ColumnLayout {
                        id: chCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 4
                        Repeater {
                            model: Backend.updateInfo.changelog || []
                            Text {
                                required property var modelData
                                text: modelData.hash + " (" + modelData.date + ") — " + modelData.subject
                                font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.m3onSurface
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                        }
                    }
                }

                // Silent auto-update switch
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: I18n.t("settings.silent_auto")
                            font.family: Theme.fontSans; font.pixelSize: 14; font.weight: Font.Medium
                            color: Theme.m3onSurface
                        }
                        Text {
                            text: I18n.t("settings.silent_hint")
                            font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                        }
                    }
                    M3Switch {
                        checked: !!(Backend.state.settings && Backend.state.settings.auto_update_silent)
                        onToggled: v => Backend.updateSettings({ auto_update_silent: v })
                    }
                }
            }
        }

        // Language Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: langRow.implicitHeight + 32
            elevation: 1

            RowLayout {
                id: langRow
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                MaterialIcon { icon: "translate"; iconSize: 22; color: Theme.primary }
                Text {
                    text: I18n.t("settings.language")
                    font.family: Theme.fontSans; font.pixelSize: 15; font.weight: Font.Medium
                    color: Theme.m3onSurface
                    Layout.fillWidth: true
                }
                M3Chip {
                    text: "Français"
                    selected: I18n.lang === "fr"
                    onClicked: Backend.updateSettings({ language: "fr" })
                }
                M3Chip {
                    text: "English"
                    selected: I18n.lang === "en"
                    onClicked: Backend.updateSettings({ language: "en" })
                }
            }
        }

        // About Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: aboutCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: aboutCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 8

                RowLayout {
                    spacing: 10
                    MaterialIcon { icon: "shield"; iconSize: 22; color: Theme.primary; filled: true }
                    Text {
                        text: I18n.t("settings.about") + " — Caelestia ControlCenter v" + Backend.version
                        font.family: Theme.fontSans; font.pixelSize: 15; font.weight: Font.DemiBold
                        color: Theme.m3onSurface
                    }
                }
                Text {
                    text: I18n.t("settings.license")
                    font.family: Theme.fontSans; font.pixelSize: 13; color: Theme.m3onSurfaceVariant
                }
                Text {
                    text: "GitHub: https://github.com/MrSchnnurbart/Caelestia-ControlCenter.git"
                    font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.primary
                }
                Text {
                    text: "Hardware: " + Backend.telemetry.system.product_name + " (" + Backend.telemetry.system.board_name + ") · Linux " + Backend.telemetry.system.kernel
                    font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                }
            }
        }
    }
}
