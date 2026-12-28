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

    property string selectedProfileId: "auto"
    property int activeFanTab: 0 // 0 = CPU, 1 = GPU
    property bool customCurveEnabled: false
    property string baseAcpi: "balanced"
    property var editCpuCurve: []
    property var editGpuCurve: []
    property bool showCreateDialog: false
    property bool dirty: false

    function _findProfile(pid) {
        for (let i = 0; i < Backend.profiles.length; ++i) {
            if (Backend.profiles[i].id === pid)
                return Backend.profiles[i];
        }
        return Backend.profiles.length > 0 ? Backend.profiles[0] : null;
    }

    function loadProfileIntoEditor(pid, force) {
        if (root.dirty && !force)
            return;
        const prof = _findProfile(pid);
        if (!prof) return;
        root.selectedProfileId = prof.id;
        root.customCurveEnabled = !!prof.custom_curve_enabled;
        root.baseAcpi = prof.platform_profile || "balanced";
        root.editCpuCurve = JSON.parse(JSON.stringify(prof.cpu_curve || []));
        root.editGpuCurve = JSON.parse(JSON.stringify(prof.gpu_curve || []));
        root.dirty = false;
    }

    Connections {
        target: Backend
        function onStateRefreshed() {
            if (root.editCpuCurve.length === 0)
                root.loadProfileIntoEditor(Backend.state.active_profile || "auto", true);
        }
    }

    Component.onCompleted: {
        if (Backend.profiles.length > 0)
            loadProfileIntoEditor(Backend.state.active_profile || "auto", true);
    }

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
                    text: I18n.t("fans.title")
                    font.family: Theme.fontSans; font.pixelSize: 26; font.weight: Font.Bold
                    color: Theme.m3onSurface
                }
                Text {
                    text: I18n.t("fans.subtitle")
                    font.family: Theme.fontSans; font.pixelSize: 13
                    color: Theme.m3onSurfaceVariant
                }
            }
            M3Button {
                text: I18n.t("fans.new_profile")
                icon: "add"
                variant: "tonal"
                onClicked: root.showCreateDialog = !root.showCreateDialog
            }
        }

        // Inline Create Custom Profile drawer
        M3Card {
            visible: root.showCreateDialog
            Layout.fillWidth: true
            implicitHeight: createRow.implicitHeight + 28
            elevation: 2
            border.color: Theme.primary

            RowLayout {
                id: createRow
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                Rectangle {
                    Layout.fillWidth: true
                    height: 38
                    radius: Theme.rMedium
                    color: Theme.surfaceContainerLow
                    border.width: 1
                    border.color: Theme.outline
                    TextInput {
                        id: newProfName
                        anchors.fill: parent
                        anchors.margins: 10
                        color: Theme.m3onSurface
                        font.family: Theme.fontSans; font.pixelSize: 13
                        verticalAlignment: Text.AlignVCenter
                        selectByMouse: true
                        Text {
                            visible: parent.text.length === 0
                            text: I18n.t("fans.profile_name")
                            color: Theme.m3onSurfaceVariant
                            font.family: Theme.fontSans; font.pixelSize: 13
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                }

                M3Button {
                    text: I18n.t("common.create")
                    icon: "check"
                    variant: "filled"
                    onClicked: {
                        const nm = newProfName.text.trim();
                        if (!nm) return;
                        Backend.saveProfile(nm, root.baseAcpi, true, root.editCpuCurve, root.editGpuCurve, null, true);
                        newProfName.text = "";
                        root.showCreateDialog = false;
                        root.dirty = false;
                    }
                }
                M3Button {
                    text: I18n.t("common.cancel")
                    variant: "text"
                    onClicked: root.showCreateDialog = false
                }
            }
        }

        // Profile selector card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: profCol.implicitHeight + 32
            elevation: 1

            ColumnLayout {
                id: profCol
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: I18n.t("fans.profiles")
                        font.family: Theme.fontSans; font.pixelSize: 15; font.weight: Font.DemiBold
                        color: Theme.m3onSurface
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "CPU " + (Backend.telemetry.fans.cpu_rpm || 0) + " RPM · GPU " + (Backend.telemetry.fans.gpu_rpm || 0) + " RPM"
                        font.family: Theme.fontMono; font.pixelSize: 12; color: Theme.primary
                    }
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: Backend.profiles
                        M3Chip {
                            required property var modelData
                            text: modelData.name + (Backend.state.active_profile === modelData.id ? " ✓" : "")
                            icon: modelData.builtin
                                  ? (modelData.id === "performance" ? "bolt" : (modelData.id === "quiet" ? "eco" : (modelData.id === "auto" ? "auto_awesome" : "balance")))
                                  : "tune"
                            selected: root.selectedProfileId === modelData.id
                            onClicked: {
                                root.loadProfileIntoEditor(modelData.id, true);
                                Backend.setFanProfile(modelData.id);
                            }
                        }
                    }
                }

                // Base ACPI + custom curve toggle + delete custom
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Text {
                        text: I18n.t("fans.base_acpi") + ":"
                        font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                    }
                    M3Chip { text: "Quiet"; selected: root.baseAcpi === "quiet"; onClicked: { root.baseAcpi = "quiet"; root.dirty = true; } }
                    M3Chip { text: "Balanced"; selected: root.baseAcpi === "balanced"; onClicked: { root.baseAcpi = "balanced"; root.dirty = true; } }
                    M3Chip { text: "Performance"; selected: root.baseAcpi === "performance"; onClicked: { root.baseAcpi = "performance"; root.dirty = true; } }

                    Item { Layout.fillWidth: true }

                    M3Button {
                        visible: {
                            const p = root._findProfile(root.selectedProfileId);
                            return p !== null && !p.builtin;
                        }
                        text: I18n.t("common.delete")
                        icon: "delete"
                        variant: "danger"
                        horizontalPadding: 14
                        verticalPadding: 6
                        onClicked: {
                            Backend.deleteProfile(root.selectedProfileId);
                            root.loadProfileIntoEditor("auto", true);
                        }
                    }
                }
            }
        }

        // Interactive Curve Editor Card
        M3Card {
            Layout.fillWidth: true
            implicitHeight: curveCol.implicitHeight + 36
            elevation: 1

            ColumnLayout {
                id: curveCol
                anchors.fill: parent
                anchors.margins: 18
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    // CPU / GPU Fan Tabs
                    M3Chip {
                        text: I18n.t("fans.cpu_fan") + " (" + (Backend.telemetry.fans.cpu_rpm || 0) + " RPM)"
                        icon: "memory"
                        selected: root.activeFanTab === 0
                        onClicked: root.activeFanTab = 0
                    }
                    M3Chip {
                        text: I18n.t("fans.gpu_fan") + " (" + (Backend.telemetry.fans.gpu_rpm || 0) + " RPM)"
                        icon: "videogame_asset"
                        selected: root.activeFanTab === 1
                        onClicked: root.activeFanTab = 1
                    }

                    Item { Layout.fillWidth: true }

                    Text {
                        text: I18n.t("fans.custom_curve_toggle")
                        font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurface
                    }
                    M3Switch {
                        checked: root.customCurveEnabled
                        onToggled: v => {
                            root.customCurveEnabled = v;
                            root.dirty = true;
                        }
                    }
                }

                Text {
                    text: root.customCurveEnabled ? I18n.t("fans.custom_curve_hint") : I18n.t("fans.auto_info")
                    font.family: Theme.fontSans; font.pixelSize: 12; color: Theme.m3onSurfaceVariant
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }

                FanCurveGraph {
                    id: graph
                    Layout.fillWidth: true
                    Layout.preferredHeight: 280
                    points: root.activeFanTab === 0 ? root.editCpuCurve : root.editGpuCurve
                    ghostPoints: root.activeFanTab === 0 ? root.editGpuCurve : root.editCpuCurve
                    currentTemp: root.activeFanTab === 0
                                 ? (Backend.telemetry.temps.cpu || 45)
                                 : (Backend.telemetry.temps.gpu || Backend.telemetry.temps.cpu || 45)
                    currentRpm: root.activeFanTab === 0 ? (Backend.telemetry.fans.cpu_rpm || 0) : (Backend.telemetry.fans.gpu_rpm || 0)
                    interactive: root.customCurveEnabled
                    curveLabel: root.activeFanTab === 0 ? "CPU" : "GPU"
                    onCurveEdited: newPts => {
                        if (root.activeFanTab === 0) root.editCpuCurve = newPts;
                        else root.editGpuCurve = newPts;
                        root.dirty = true;
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    M3Button {
                        visible: {
                            const p = root._findProfile(root.selectedProfileId);
                            return p !== null && !!p.builtin;
                        }
                        text: I18n.t("fans.reset_default")
                        icon: "restart_alt"
                        variant: "outlined"
                        onClicked: {
                            Backend.resetProfile(root.selectedProfileId);
                            root.dirty = false;
                        }
                    }

                    Item { Layout.fillWidth: true }

                    M3Button {
                        text: I18n.t("fans.apply_curve")
                        icon: "check"
                        variant: "filled"
                        onClicked: {
                            const p = root._findProfile(root.selectedProfileId);
                            const name = p ? p.name : root.selectedProfileId;
                            Backend.saveProfile(
                                name,
                                root.baseAcpi,
                                root.customCurveEnabled,
                                root.editCpuCurve,
                                root.editGpuCurve,
                                root.selectedProfileId,
                                true
                            );
                            root.dirty = false;
                        }
                    }
                }
            }
        }
    }
}
