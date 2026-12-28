import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import "core"
import "components"
import "pages"

ShellRoot {
    id: appRoot

    IpcHandler {
        target: "controlcenter"

        function toggle(): void {
            mainWin.visible = !mainWin.visible;
        }
        function show(): void {
            mainWin.visible = true;
        }
        function close(): void {
            Qt.quit();
        }
    }

    FloatingWindow {
        id: mainWin

        visible: true
        title: "Caelestia ControlCenter"
        implicitWidth: 1080
        implicitHeight: 740
        minimumSize.width: 860
        minimumSize.height: 580

        surfaceFormat.opaque: false
        color: Qt.alpha(Theme.surface, 0.94)

        onVisibleChanged: {
            if (!visible)
                Qt.quit();
        }

        property int currentPage: 0

        readonly property var navItems: [
            { icon: "dashboard", key: "nav.dashboard" },
            { icon: "mode_fan", key: "nav.fans" },
            { icon: "keyboard", key: "nav.rgb" },
            { icon: "battery_saver", key: "nav.power" },
            { icon: "keyboard_command_key", key: "nav.hotkeys" },
            { icon: "settings", key: "nav.settings" }
        ]

        RowLayout {
            anchors.fill: parent
            spacing: 0

            // Left Material 3 Expressive Navigation Rail
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 226
                color: Qt.alpha(Theme.surfaceContainerLow, 0.92)

                Rectangle {
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.right: parent.right
                    width: 1
                    color: Qt.alpha(Theme.outlineVariant, 0.45)
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    // App Branding Header
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 12
                        spacing: 10

                        Rectangle {
                            width: 40; height: 40; radius: 14
                            color: Theme.primaryContainer
                            MaterialIcon {
                                anchors.centerIn: parent
                                icon: "tune"
                                iconSize: 22
                                filled: true
                                color: Theme.m3onPrimaryContainer
                            }
                        }

                        ColumnLayout {
                            spacing: 0
                            Text {
                                text: "Caelestia"
                                font.family: Theme.fontSans; font.pixelSize: 16; font.weight: Font.Bold
                                color: Theme.m3onSurface
                            }
                            Text {
                                text: "ControlCenter"
                                font.family: Theme.fontSans; font.pixelSize: 12; font.weight: Font.Medium
                                color: Theme.primary
                            }
                        }
                    }

                    // Navigation Pills
                    Repeater {
                        model: mainWin.navItems

                        Rectangle {
                            required property var modelData
                            required property int index

                            readonly property bool active: mainWin.currentPage === index
                            Layout.fillWidth: true
                            height: 46
                            radius: Theme.rFull
                            color: active ? Theme.secondaryContainer : (navMa.containsMouse ? Qt.alpha(Theme.m3onSurface, 0.06) : "transparent")

                            Behavior on color { ColorAnimation { duration: Theme.animFast } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 16
                                anchors.rightMargin: 14
                                spacing: 12

                                MaterialIcon {
                                    icon: modelData.icon
                                    iconSize: 20
                                    filled: active
                                    color: active ? Theme.m3onSecondaryContainer : Theme.m3onSurfaceVariant
                                }

                                Text {
                                    text: I18n.t(modelData.key)
                                    font.family: Theme.fontSans
                                    font.pixelSize: 13
                                    font.weight: active ? Font.DemiBold : Font.Medium
                                    color: active ? Theme.m3onSecondaryContainer : Theme.m3onSurface
                                    Layout.fillWidth: true
                                }

                                // Update dot indicator on Settings tab
                                Rectangle {
                                    visible: index === 5 && Backend.updateInfo.update_available === true
                                    width: 8; height: 8; radius: 4
                                    color: Theme.primary
                                }
                            }

                            MouseArea {
                                id: navMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: mainWin.currentPage = index
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    // Live Caelestia Theme Pill at rail bottom
                    M3Card {
                        Layout.fillWidth: true
                        implicitHeight: themeFoot.implicitHeight + 20
                        elevation: 1
                        RowLayout {
                            id: themeFoot
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 8
                            Rectangle {
                                width: 14; height: 14; radius: 7
                                color: Theme.primary
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                Text {
                                    text: Theme.schemeName
                                    font.family: Theme.fontSans; font.pixelSize: 11; font.weight: Font.DemiBold
                                    color: Theme.m3onSurface
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                                Text {
                                    text: "v" + Backend.version + " · " + Theme.mode
                                    font.family: Theme.fontMono; font.pixelSize: 10
                                    color: Theme.m3onSurfaceVariant
                                }
                            }
                        }
                    }
                }
            }

            // Main Content Area
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                StackLayout {
                    anchors.fill: parent
                    anchors.margins: 24
                    currentIndex: mainWin.currentPage

                    DashboardPage { onNavigateTo: idx => mainWin.currentPage = idx }
                    FansPage {}
                    RgbPage {}
                    PowerDisplayPage {}
                    HotkeysPage {}
                    SettingsPage {}
                }

                // Floating Material 3 Snackbar / Status Banner
                Rectangle {
                    visible: Backend.statusBanner.length > 0
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 20
                    width: Math.min(parent.width - 40, snackRow.implicitWidth + 32)
                    height: 44
                    radius: Theme.rFull
                    color: Backend.statusBannerType === "error"
                           ? Theme.errorContainer
                           : (Backend.statusBannerType === "warn" ? Theme.warningContainer : Theme.primaryContainer)
                    border.width: 1
                    border.color: Backend.statusBannerType === "error" ? Theme.error : Theme.primary

                    RowLayout {
                        id: snackRow
                        anchors.centerIn: parent
                        spacing: 8
                        MaterialIcon {
                            icon: Backend.statusBannerType === "error" ? "error" : (Backend.statusBannerType === "warn" ? "warning" : "check_circle")
                            iconSize: 18
                            color: Backend.statusBannerType === "error" ? Theme.m3onErrorContainer : Theme.m3onPrimaryContainer
                        }
                        Text {
                            text: Backend.statusBanner
                            font.family: Theme.fontSans; font.pixelSize: 12; font.weight: Font.Medium
                            color: Backend.statusBannerType === "error" ? Theme.m3onErrorContainer : Theme.m3onPrimaryContainer
                            elide: Text.ElideRight
                            Layout.maximumWidth: mainWin.width - 340
                        }
                    }
                }
            }
        }
    }
}
