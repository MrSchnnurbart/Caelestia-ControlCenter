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

    property var editableHotkeys: []

    function syncFromBackend() {
        if (Backend.state && Backend.state.hotkeys && Backend.state.hotkeys.length > 0)
            root.editableHotkeys = JSON.parse(JSON.stringify(Backend.state.hotkeys));
    }

    Connections {
        target: Backend
        function onStateRefreshed() {
            if (root.editableHotkeys.length === 0)
                root.syncFromBackend();
        }
    }

    Component.onCompleted: syncFromBackend()

    ColumnLayout {
        id: col
        width: root.width
        spacing: 16

        // Header
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: I18n.t("hotkeys.title")
                    font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                    color: Theme.m3onSurface
                }
                Text {
                    text: I18n.t("hotkeys.subtitle")
                    font.family: Theme.fontSans; font.pixelSize: 13
                    color: Theme.m3onSurfaceVariant
                }
            }
            M3Button {
                text: I18n.t("hotkeys.sync")
                icon: "sync"
                variant: "filled"
                onClicked: Backend.saveHotkeys(root.editableHotkeys)
            }
        }

        // Hint card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: hintRow.implicitHeight + 24
            elevation: 0
            RowLayout {
                id: hintRow
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10
                MaterialIcon { icon: "info"; iconSize: 18; color: Theme.primary }
                Text {
                    text: I18n.t("hotkeys.hint")
                    font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }
        }

        // Hotkey list
        Repeater {
            model: root.editableHotkeys

            M3Card {
                required property var modelData
                required property int index

                Layout.fillWidth: true
                implicitHeight: hkRow.implicitHeight + 24
                elevation: 1

                RowLayout {
                    id: hkRow
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12

                    // Hardware keycap badge
                    Rectangle {
                        Layout.preferredWidth: 140
                        height: 36
                        radius: Theme.rSmall
                        color: Theme.secondaryContainer
                        border.width: 1
                        border.color: Qt.alpha(Theme.primary, 0.35)
                        Text {
                            anchors.centerIn: parent
                            text: modelData.hw_label || modelData.primary_key
                            font.family: Theme.fontMono; font.pixelSize: 11; font.weight: Font.DemiBold
                            color: Theme.m3onSecondaryContainer
                        }
                    }

                    // Description + editable keysym
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text {
                            text: I18n.lang === "en" ? (modelData.label_en || modelData.label_fr) : (modelData.label_fr || modelData.label_en)
                            font.family: Theme.fontSans; font.pixelSize: 13; font.weight: Font.Medium
                            color: Theme.m3onSurface
                        }
                        Text {
                            text: "Hyprland: " + (modelData.keys ? modelData.keys.join(", ") : modelData.primary_key)
                                  + "  →  caelestia-cc hotkey " + modelData.action
                            font.family: Theme.fontMono; font.pixelSize: 11; color: Theme.m3onSurfaceVariant
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }

                    M3Button {
                        text: I18n.t("hotkeys.test")
                        icon: "play_arrow"
                        variant: "tonal"
                        horizontalPadding: 12
                        verticalPadding: 6
                        visible: modelData.action !== "armoury"
                        onClicked: Backend.testHotkey(modelData.action)
                    }

                    M3Switch {
                        checked: !!modelData.enabled
                        onToggled: val => {
                            const updated = JSON.parse(JSON.stringify(root.editableHotkeys));
                            updated[index].enabled = val;
                            root.editableHotkeys = updated;
                            Backend.saveHotkeys(updated);
                        }
                    }
                }
            }
        }
    }
}
