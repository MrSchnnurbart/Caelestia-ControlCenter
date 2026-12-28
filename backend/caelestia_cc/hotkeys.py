"""ASUS TUF F16 special/FN hotkey actions, Caelestia toast IPC, and Hyprland Lua bind generator."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .client import ControlCenterClient, DaemonUnavailableError
from .constants import DEFAULT_HOTKEYS, HYPR_BINDS_FILE, USER_CONFIG_DIR

TOUCHPAD_STATE_FILE = USER_CONFIG_DIR / ".touchpad-disabled"
DISPLAY_MODE_FILE = USER_CONFIG_DIR / ".display-mode"

RGB_MODE_LABELS = {
    "static": "Statique",
    "breathing": "Respiration",
    "color_cycle": "Cycle Couleurs",
    "strobe": "Stroboscope",
    "caelestia_sync": "Synchro Caelestia",
    "temp_reactive": "Température CPU",
    "rainbow_smooth": "Arc-en-ciel",
}


def send_toast(title: str, message: str, icon: str = "tune", level: str = "info") -> None:
    """Send a notification toast via Caelestia Shell IPC, falling back to notify-send."""
    if level not in ("info", "success", "warn", "error"):
        level = "info"
    caelestia_bin = shutil.which("caelestia")
    if caelestia_bin:
        try:
            proc = subprocess.run(
                [caelestia_bin, "shell", "ipc", "toaster", level, title, message, icon],
                capture_output=True,
                timeout=2.0,
                check=False,
            )
            if proc.returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass

    notify_bin = shutil.which("notify-send")
    if notify_bin:
        try:
            subprocess.run(
                [notify_bin, "-u", "low", "-a", "Caelestia ControlCenter", title, message],
                capture_output=True,
                timeout=2.0,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass


def detect_touchpad_name(hyprctl_output: str | None = None) -> str | None:
    """Detect the active touchpad device name from `hyprctl devices -j`."""
    raw = hyprctl_output
    if raw is None:
        hyprctl = shutil.which("hyprctl")
        if not hyprctl:
            return None
        try:
            proc = subprocess.run([hyprctl, "devices", "-j"], capture_output=True, text=True, timeout=2.0, check=False)
            if proc.returncode != 0:
                return None
            raw = proc.stdout
        except (OSError, subprocess.TimeoutExpired):
            return None

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None

    mice = data.get("mice", []) if isinstance(data, dict) else []
    for dev in mice:
        name = str(dev.get("name", ""))
        if any(tok in name.lower() for tok in ("touchpad", "synaptics", "elan", "asup")):
            return name
    return None


def toggle_touchpad() -> dict[str, Any]:
    """Enable/disable the laptop touchpad via Hyprland keyword."""
    name = detect_touchpad_name()
    if not name:
        send_toast("Touchpad", "Pavé tactile introuvable sous Hyprland", "touchpad_mouse_off", "warn")
        return {"ok": False, "error": "Touchpad device not found"}

    TOUCHPAD_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    currently_disabled = TOUCHPAD_STATE_FILE.exists()
    new_enabled = currently_disabled  # toggle

    hyprctl = shutil.which("hyprctl")
    if hyprctl:
        subprocess.run(
            [hyprctl, "keyword", f"device[{name}]:enabled", "true" if new_enabled else "false"],
            capture_output=True,
            timeout=2.0,
            check=False,
        )

    if new_enabled:
        TOUCHPAD_STATE_FILE.unlink(missing_ok=True)
        send_toast("Touchpad activé", name, "touchpad_mouse", "info")
    else:
        TOUCHPAD_STATE_FILE.write_text("1\n", encoding="utf-8")
        send_toast("Touchpad désactivé", name, "touchpad_mouse_off", "info")

    return {"ok": True, "device": name, "enabled": new_enabled}


def toggle_airplane_mode() -> dict[str, Any]:
    """Toggle Airplane Mode (Wi-Fi + Bluetooth) via rfkill."""
    rfkill = shutil.which("rfkill")
    if not rfkill:
        return {"ok": False, "error": "rfkill not installed"}

    proc = subprocess.run([rfkill, "--json"], capture_output=True, text=True, timeout=2.0, check=False)
    all_blocked = False
    if proc.returncode == 0:
        try:
            data = json.loads(proc.stdout)
            entries = next(iter(data.values()), []) if isinstance(data, dict) else []
            soft_states = [str(e.get("soft", "")).lower() == "blocked" for e in entries]
            all_blocked = bool(soft_states) and all(soft_states)
        except (json.JSONDecodeError, StopIteration):
            pass

    if all_blocked:
        subprocess.run([rfkill, "unblock", "all"], capture_output=True, timeout=2.0, check=False)
        send_toast("Mode Avion désactivé", "Wi-Fi & Bluetooth rétablis", "airplanemode_inactive", "info")
        return {"ok": True, "airplane": False}

    subprocess.run([rfkill, "block", "all"], capture_output=True, timeout=2.0, check=False)
    send_toast("Mode Avion activé", "Wi-Fi & Bluetooth coupés", "airplanemode_active", "warn")
    return {"ok": True, "airplane": True}


def cycle_display_mode(monitors_json: str | None = None) -> dict[str, Any]:
    """Cycle multi-monitor layout (extended -> mirror -> external -> internal) via hyprctl."""
    hyprctl = shutil.which("hyprctl")
    raw = monitors_json
    if raw is None:
        if not hyprctl:
            return {"ok": False, "error": "hyprctl not installed"}
        proc = subprocess.run([hyprctl, "monitors", "all", "-j"], capture_output=True, text=True, timeout=2.0, check=False)
        if proc.returncode != 0:
            proc = subprocess.run([hyprctl, "monitors", "-j"], capture_output=True, text=True, timeout=2.0, check=False)
        raw = proc.stdout

    try:
        monitors = json.loads(raw)
    except json.JSONDecodeError:
        return {"ok": False, "error": "Unable to parse hyprctl monitors"}

    if not isinstance(monitors, list) or len(monitors) < 2:
        send_toast("Affichage (Fn+F9)", "Aucun écran externe détecté (eDP-1 actif)", "monitor", "info")
        return {"ok": True, "mode": "single", "monitors": len(monitors) if isinstance(monitors, list) else 0}

    internal = next((m["name"] for m in monitors if str(m.get("name", "")).startswith("eDP")), monitors[0]["name"])
    external = next((m["name"] for m in monitors if m["name"] != internal), monitors[1]["name"])

    modes = ["extended", "mirror", "external", "internal"]
    cur = DISPLAY_MODE_FILE.read_text(encoding="utf-8").strip() if DISPLAY_MODE_FILE.exists() else "extended"
    next_mode = modes[(modes.index(cur) + 1) % len(modes)] if cur in modes else "extended"

    if hyprctl:
        if next_mode == "extended":
            subprocess.run([hyprctl, "keyword", "monitor", f"{internal},preferred,auto,1"], check=False)
            subprocess.run([hyprctl, "keyword", "monitor", f"{external},preferred,auto-right,1"], check=False)
            msg = f"Étendu ({internal} + {external})"
        elif next_mode == "mirror":
            subprocess.run([hyprctl, "keyword", "monitor", f"{internal},preferred,auto,1"], check=False)
            subprocess.run([hyprctl, "keyword", "monitor", f"{external},preferred,auto,1,mirror,{internal}"], check=False)
            msg = f"Miroir ({external} ← {internal})"
        elif next_mode == "external":
            subprocess.run([hyprctl, "keyword", "monitor", f"{external},preferred,auto,1"], check=False)
            subprocess.run([hyprctl, "keyword", "monitor", f"{internal},disable"], check=False)
            msg = f"Écran externe uniquement ({external})"
        else:
            subprocess.run([hyprctl, "keyword", "monitor", f"{internal},preferred,auto,1"], check=False)
            subprocess.run([hyprctl, "keyword", "monitor", f"{external},disable"], check=False)
            msg = f"Écran interne uniquement ({internal})"
    else:
        msg = next_mode

    DISPLAY_MODE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DISPLAY_MODE_FILE.write_text(f"{next_mode}\n", encoding="utf-8")
    send_toast("Affichage (Fn+F9)", msg, "desktop_windows", "info")
    return {"ok": True, "mode": next_mode, "internal": internal, "external": external}


def trigger_screenshot() -> dict[str, Any]:
    """Launch Caelestia region screenshot tool (Fn+F6)."""
    caelestia_bin = shutil.which("caelestia")
    if caelestia_bin:
        subprocess.Popen([caelestia_bin, "screenshot", "region", "-e"], start_new_session=True)
        return {"ok": True, "command": "caelestia screenshot region -e"}
    return {"ok": False, "error": "caelestia CLI not found"}


def handle_hotkey(action: str, client: ControlCenterClient, repo_root: Path | None = None) -> dict[str, Any]:
    """Dispatch a special ASUS / FN hotkey action with Caelestia Toaster feedback."""
    if action == "armoury":
        from .cli import _launch_or_toggle_ui

        rc = _launch_or_toggle_ui(toggle=True)
        return {"ok": rc == 0, "action": "armoury"}

    if action == "aura":
        try:
            resp = client.request("cycle_rgb_mode")
            if resp.get("ok"):
                mode = resp["rgb"]["mode"]
                label = RGB_MODE_LABELS.get(mode, mode)
                send_toast("Clavier RGB (Aura)", f"Effet : {label}", "keyboard", "info")
            return resp
        except DaemonUnavailableError as exc:
            send_toast("Caelestia ControlCenter", "Daemon non démarré (lancez ./install.sh)", "warning", "warn")
            return {"ok": False, "error": str(exc)}

    if action == "fan":
        try:
            resp = client.request("cycle_fan_profile")
            if resp.get("ok"):
                prof = resp["profile"]
                send_toast("Profil Ventilateurs", f"Actif : {prof['name']}", "mode_fan", "info")
            return resp
        except DaemonUnavailableError as exc:
            send_toast("Caelestia ControlCenter", "Daemon non démarré (lancez ./install.sh)", "warning", "warn")
            return {"ok": False, "error": str(exc)}

    if action in ("kbd-up", "kbd-down"):
        delta = 1 if action == "kbd-up" else -1
        try:
            resp = client.request("step_rgb_brightness", {"delta": delta})
            if resp.get("ok"):
                lvl = resp["brightness"]
                mx = resp["max_brightness"]
                pct = int(round((lvl / mx) * 100)) if mx else 0
                send_toast("Luminosité clavier", f"Niveau {lvl}/{mx} ({pct}%)", "backlight_high" if lvl > 0 else "backlight_low", "info")
            return resp
        except DaemonUnavailableError as exc:
            send_toast("Caelestia ControlCenter", "Daemon non démarré (lancez ./install.sh)", "warning", "warn")
            return {"ok": False, "error": str(exc)}

    if action == "touchpad":
        return toggle_touchpad()

    if action == "screenshot":
        return trigger_screenshot()

    if action == "airplane":
        return toggle_airplane_mode()

    if action == "display":
        return cycle_display_mode()

    return {"ok": False, "error": f"Unknown hotkey action: {action}"}


def render_hyprland_binds_lua(
    hotkeys: list[dict[str, Any]] | None = None,
    cli_bin: str = "caelestia-cc",
) -> str:
    """Render Hyprland Lua keybinds compatible with Caelestia's hyprland.lua API."""
    entries = hotkeys if hotkeys is not None else DEFAULT_HOTKEYS
    lines = [
        "-- Auto-generated by Caelestia ControlCenter — do not edit manually.",
        "-- Re-generate anytime via `caelestia-cc sync-binds` or inside the Hotkeys page.",
        "",
    ]
    for item in entries:
        if not item.get("enabled", True):
            continue
        action = str(item.get("action", "")).strip()
        if not action:
            continue
        keys = item.get("keys") or ([item["primary_key"]] if item.get("primary_key") else [])
        desc = str(item.get("label_en") or item.get("label_fr") or action).replace('"', '\\"')
        locked = bool(item.get("locked", False))
        for key in keys:
            key_s = str(key).strip()
            if not key_s:
                continue
            opts = f'{{ locked = {"true" if locked else "false"}, description = "ControlCenter: {desc}" }}'
            lines.append(f'hl.bind("{key_s}", hl.dsp.exec_cmd("{cli_bin} hotkey {action}"), {opts})')
    lines.append("")
    return "\n".join(lines)


def write_hyprland_binds(
    hotkeys: list[dict[str, Any]] | None = None,
    output_path: Path = HYPR_BINDS_FILE,
    cli_bin: str = "caelestia-cc",
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = render_hyprland_binds_lua(hotkeys, cli_bin=cli_bin)
    output_path.write_text(content, encoding="utf-8")
    return output_path


def reload_hyprland() -> bool:
    hyprctl = shutil.which("hyprctl")
    if not hyprctl or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return False
    try:
        proc = subprocess.run([hyprctl, "reload"], capture_output=True, timeout=3.0, check=False)
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
