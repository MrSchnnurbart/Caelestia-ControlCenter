pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property string repoRoot: Quickshell.env("CAELESTIA_CC_ROOT") || (Quickshell.env("HOME") + "/Projects/Caelestia-ControlCenter")
    property string version: "1.0.0"
    property bool daemonConnected: false
    property bool ready: false
    property bool busy: false
    property string statusBanner: ""
    property string statusBannerType: "info"

    property var telemetry: ({
        temps: { cpu: 0, gpu: null, nvme: 0, ram: 0, wifi: 0, acpi: 0 },
        fans: { cpu_rpm: 0, gpu_rpm: 0, platform_profile: "balanced", curves: { supported: true, cpu_enabled: false, gpu_enabled: false, cpu_curve: [], gpu_curve: [] } },
        system: { cpu_usage_pct: 0, memory: { used_mb: 0, total_mb: 1, usage_pct: 0 }, product_name: "ASUS TUF Gaming F16", board_name: "", kernel: "" },
        battery: { present: true, capacity: 0, status: "Unknown", power_w: 0, voltage_v: 0, health_pct: 100, charge_limit: 80, cycle_count: 0, model: "" },
        display: { panel_overdrive: false, panel_overdrive_supported: true },
        kbd: { brightness: 1, max_brightness: 3, rgb_supported: true, rgb_state_supported: true }
    })

    property var state: ({
        active_profile: "auto",
        rgb: { mode: "caelestia_sync", color: "#f3b6c7", speed: "medium", brightness: 2, caelestia_token: "primary", power_state: { boot: true, awake: true, sleep: false, shutdown: false } },
        battery_limit: 80,
        panel_overdrive: false,
        settings: { language: "fr", auto_update_silent: false, check_updates_on_start: true },
        hotkeys: []
    })

    property var profiles: []
    property var gitInfo: ({ version: "1.0.0", branch: "main", commit: "dev", remote_url: "https://github.com/MrSchnnurbart/Caelestia-ControlCenter.git", dirty: false })
    property var updateInfo: ({ ok: true, update_available: false, behind: 0, remote_version: "1.0.0", changelog: [], checked: false, error: "" })

    signal stateRefreshed()

    function _cliCommand(rpcObj) {
        const payload = JSON.stringify(rpcObj);
        return [
            "/usr/bin/env",
            "CAELESTIA_CC_ROOT=" + root.repoRoot,
            "PYTHONPATH=" + root.repoRoot + "/backend",
            "python3", "-m", "caelestia_cc.cli", "rpc", payload
        ];
    }

    function showBanner(msg, kind) {
        root.statusBanner = msg;
        root.statusBannerType = kind || "info";
        bannerTimer.restart();
    }

    function runRpc(cmd, params, callback) {
        const proc = rpcProcComp.createObject(root, {
            command: root._cliCommand({ cmd: cmd, params: params || {} }),
            cb: callback || null
        });
        proc.running = true;
    }

    function refreshStatus() {
        if (!statusProc.running)
            statusProc.running = true;
    }

    function refreshGitInfo() {
        runRpc("get_git_info", {}, function(res) {
            if (res && res.ok)
                root.gitInfo = res;
        });
    }

    function checkUpdates(silent) {
        root.busy = true;
        runRpc("check_update", {}, function(res) {
            root.busy = false;
            if (res) {
                res.checked = true;
                root.updateInfo = res;
                if (!silent) {
                    if (res.update_available)
                        root.showBanner(I18n.t("dash.update_banner") + " (+" + res.behind + ")", "info");
                    else if (res.ok)
                        root.showBanner(I18n.t("settings.up_to_date"), "success");
                    else
                        root.showBanner(res.error || "Update check failed", "error");
                }
            }
        });
    }

    function applyUpdate() {
        root.busy = true;
        runRpc("apply_update", {}, function(res) {
            root.busy = false;
            if (res && res.ok && res.updated) {
                root.showBanner(res.message || "Updated!", "success");
                root.refreshGitInfo();
                root.checkUpdates(true);
            } else {
                root.showBanner((res && (res.error || res.message)) || "Update failed", res && res.ok ? "info" : "error");
            }
        });
    }

    function setFanProfile(profileId) {
        runRpc("set_fan_profile", { profile_id: profileId }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Profil activé : " + (res.profile ? res.profile.name : profileId), "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "warn");
            }
        });
    }

    function saveProfile(name, platformProfile, customEnabled, cpuCurve, gpuCurve, profileId, activate) {
        runRpc("save_profile", {
            name: name,
            platform_profile: platformProfile,
            custom_curve_enabled: customEnabled,
            cpu_curve: cpuCurve,
            gpu_curve: gpuCurve,
            profile_id: profileId || null,
            activate: !!activate
        }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner(res.warning || ("Profil enregistré : " + name), res.warning ? "warn" : "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "error");
            }
        });
    }

    function renameProfile(profileId, newName) {
        runRpc("rename_profile", { profile_id: profileId, new_name: newName }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Profil renommé", "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "error");
            }
        });
    }

    function deleteProfile(profileId) {
        runRpc("delete_profile", { profile_id: profileId }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Profil supprimé", "info");
            } else if (res && res.error) {
                root.showBanner(res.error, "error");
            }
        });
    }

    function resetProfile(profileId) {
        runRpc("reset_profile", { profile_id: profileId }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Courbe par défaut restaurée", "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "warn");
            }
        });
    }

    function applyRgb(params) {
        runRpc("set_rgb", params, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                if (params.persist_nvram)
                    root.showBanner("Mode RGB enregistré en mémoire clavier", "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "warn");
            }
        });
    }

    function setBatteryLimit(limit) {
        runRpc("set_battery_limit", { limit: Math.round(limit) }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Limite de charge fixée à " + res.battery_limit + "%", "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "warn");
            }
        });
    }

    function setPanelOverdrive(enabled) {
        runRpc("set_panel_overdrive", { enabled: !!enabled }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Panel Overdrive " + (res.panel_overdrive ? "activé" : "désactivé"), "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "warn");
            }
        });
    }

    function updateSettings(updates) {
        if (updates.language)
            I18n.lang = updates.language;
        runRpc("update_settings", updates, function(res) {
            if (res && res.ok)
                root.refreshStatus();
        });
    }

    function saveHotkeys(hotkeysList) {
        runRpc("update_hotkeys", { hotkeys: hotkeysList, reload_hyprland: true }, function(res) {
            if (res && res.ok) {
                root.refreshStatus();
                root.showBanner("Raccourcis synchronisés avec Hyprland", "success");
            } else if (res && res.error) {
                root.showBanner(res.error, "error");
            }
        });
    }

    function testHotkey(action) {
        runRpc("test_hotkey", { action: action }, function(res) {
            if (res && res.ok)
                root.refreshStatus();
            else if (res && res.error)
                root.showBanner(res.error, "warn");
        });
    }

    Timer {
        id: bannerTimer
        interval: 4500
        onTriggered: root.statusBanner = ""
    }

    Timer {
        id: pollTimer
        interval: 1500
        running: true
        repeat: true
        onTriggered: root.refreshStatus()
    }

    Process {
        id: statusProc
        command: root._cliCommand({ cmd: "get_status", params: {} })
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const data = JSON.parse(text);
                    if (data && data.ok) {
                        root.version = data.version || root.version;
                        root.daemonConnected = !!data.daemon_connected;
                        root.telemetry = data.telemetry || root.telemetry;
                        root.state = data.state || root.state;
                        root.profiles = data.profiles || root.profiles;
                        if (!root.ready && data.state && data.state.settings && data.state.settings.language)
                            I18n.lang = data.state.settings.language;
                        root.ready = true;
                        root.stateRefreshed();
                    }
                } catch (e) {
                    console.warn("Caelestia ControlCenter status parse error:", e);
                }
            }
        }
    }

    Component {
        id: rpcProcComp
        Process {
            id: p
            property var cb: null
            stdout: StdioCollector {
                onStreamFinished: {
                    let parsed = null;
                    try {
                        parsed = JSON.parse(text);
                    } catch (e) {
                        parsed = { ok: false, error: text.trim() || "Invalid JSON response" };
                    }
                    if (p.cb)
                        p.cb(parsed);
                }
            }
            onExited: {
                p.destroy();
            }
        }
    }

    Component.onCompleted: {
        refreshStatus();
        refreshGitInfo();
    }
}
