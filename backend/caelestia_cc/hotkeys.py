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


def send_toast_to_active_user(title: str, message: str, icon: str = "tune", level: str = "info") -> None:
    """Send a Caelestia toast from root daemon to the active desktop user session."""
    if os.geteuid() != 0:
        send_toast(title, message, icon, level)
        return

    import pwd

    run_user = Path("/run/user")
    if not run_user.is_dir():
        return

    for entry in sorted(run_user.iterdir()):
        if not entry.name.isdigit():
            continue
        uid = int(entry.name)
        if uid < 1000:
            continue
        if not (entry / "quickshell").exists() and not (entry / "hypr").exists():
            continue
        try:
            pw = pwd.getpwuid(uid)
        except KeyError:
            continue

        env = {
            "HOME": pw.pw_dir,
            "USER": pw.pw_name,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "XDG_RUNTIME_DIR": str(entry),
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={entry}/bus",
            "PATH": "/usr/local/bin:/usr/bin:/bin",
        }
        # Detect active Wayland display socket (required by quickshell / caelestia shell ipc)
        wl_sockets = sorted(
            p.name for p in entry.glob("wayland-*") if not p.name.endswith(".lock") and p.is_socket()
        )
        if wl_sockets:
            env["WAYLAND_DISPLAY"] = wl_sockets[0]
        hypr_dir = entry / "hypr"
        if hypr_dir.is_dir():
            sigs = [d.name for d in hypr_dir.iterdir() if d.is_dir()]
            if sigs:
                env["HYPRLAND_INSTANCE_SIGNATURE"] = sigs[0]

        caelestia_bin = shutil.which("caelestia")
        cmd = (
            [caelestia_bin, "shell", "ipc", "toaster", level, title, message, icon]
            if caelestia_bin
            else [shutil.which("notify-send") or "notify-send", "-u", "low", title, message]
        )
        try:
            subprocess.Popen(
                cmd,
                user=uid,
                group=pw.pw_gid,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            continue


def detect_touchpad_devices(hyprctl_output: str | None = None) -> list[str]:
    """Detect the laptop touchpad and any sibling HID mouse interface sharing its prefix."""
    raw = hyprctl_output
    if raw is None:
        hyprctl = shutil.which("hyprctl")
        if not hyprctl:
            return []
        try:
            proc = subprocess.run([hyprctl, "devices", "-j"], capture_output=True, text=True, timeout=2.0, check=False)
            if proc.returncode != 0:
                return []
            raw = proc.stdout
        except (OSError, subprocess.TimeoutExpired):
            return []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []

    mice = [str(dev.get("name", "")) for dev in (data.get("mice", []) if isinstance(data, dict) else []) if dev.get("name")]
    primary = [n for n in mice if any(tok in n.lower() for tok in ("touchpad", "synaptics", "elan"))]
    if not primary:
        primary = [n for n in mice if "asup" in n.lower()]
    if not primary:
        return []

    # Include sibling I2C HID interfaces (e.g. asup1205:00-093a:2008-mouse alongside -touchpad)
    # Keep primary touchpad device first for clean toast display
    prefixes = {n.rsplit("-", 1)[0] for n in primary if "-" in n}
    devices: list[str] = list(primary)
    for n in mice:
        if n not in devices and any(n.startswith(pref + "-") for pref in prefixes):
            devices.append(n)
    return devices


def detect_touchpad_name(hyprctl_output: str | None = None) -> str | None:
    """Detect the primary touchpad device name from `hyprctl devices -j`."""
    devs = detect_touchpad_devices(hyprctl_output)
    for d in devs:
        if "touchpad" in d.lower():
            return d
    return devs[0] if devs else None


def toggle_touchpad() -> dict[str, Any]:
    """Enable/disable the laptop touchpad via Hyprland Lua `hl.device(...)` (or legacy keyword fallback)."""
    devices = detect_touchpad_devices()
    if not devices:
        send_toast("Touchpad", "Pavé tactile introuvable sous Hyprland", "touchpad_mouse_off", "warn")
        return {"ok": False, "error": "Touchpad device not found"}

    TOUCHPAD_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    currently_disabled = TOUCHPAD_STATE_FILE.exists()
    new_enabled = currently_disabled  # toggle
    lua_bool = "true" if new_enabled else "false"

    hyprctl = shutil.which("hyprctl")
    applied = False
    if hyprctl:
        # Hyprland 0.57+ Lua config uses `hyprctl eval 'hl.device({ name = "...", enabled = false })'`
        lua_stmts = "; ".join(
            f'hl.device({{ name = "{dev.replace(chr(34), "")}", enabled = {lua_bool} }})'
            for dev in devices
        )
        proc = subprocess.run([hyprctl, "eval", lua_stmts], capture_output=True, text=True, timeout=2.0, check=False)
        if proc.returncode == 0 and "error" not in proc.stdout.lower():
            applied = True
        else:
            # Fallback for non-Lua Hyprland setups
            for dev in devices:
                r = subprocess.run(
                    [hyprctl, "keyword", f"device[{dev}]:enabled", lua_bool],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                    check=False,
                )
                if r.returncode == 0 and "ok" in r.stdout.lower():
                    applied = True

    if new_enabled:
        TOUCHPAD_STATE_FILE.unlink(missing_ok=True)
        send_toast("Touchpad activé", devices[0], "touchpad_mouse", "info")
    else:
        TOUCHPAD_STATE_FILE.write_text("1\n", encoding="utf-8")
        send_toast("Touchpad désactivé", devices[0], "touchpad_mouse_off", "info")

    return {"ok": True, "device": devices[0], "devices": devices, "enabled": new_enabled, "applied": applied}


def read_rfkill_soft_states(rfkill_sysfs: Path = Path("/sys/class/rfkill")) -> list[bool]:
    """Read soft-block states (True = blocked, False = unblocked) locale-independently."""
    states: list[bool] = []
    if rfkill_sysfs.is_dir():
        for entry in sorted(rfkill_sysfs.glob("rfkill*")):
            soft_file = entry / "soft"
            if soft_file.is_file():
                try:
                    states.append(soft_file.read_text(encoding="utf-8").strip() == "1")
                except OSError:
                    continue
    if states:
        return states

    rfkill = shutil.which("rfkill")
    if rfkill:
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        proc = subprocess.run([rfkill, "--json"], capture_output=True, text=True, env=env, timeout=2.0, check=False)
        if proc.returncode == 0:
            try:
                data = json.loads(proc.stdout)
                entries = next(iter(data.values()), []) if isinstance(data, dict) else []
                states = [str(e.get("soft", "")).lower() == "blocked" for e in entries]
            except (json.JSONDecodeError, StopIteration):
                pass
    return states


def kernel_handles_rfkill_key(proc_input_devices: Path = Path("/proc/bus/input/devices")) -> bool:
    """Return True if the Linux kernel rfkill-input handler is attached to input devices."""
    try:
        text = proc_input_devices.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    for line in text.splitlines():
        if line.startswith("H: Handlers=") and "rfkill" in line.split():
            return True
    return False


def toggle_airplane_mode(
    rfkill_sysfs: Path = Path("/sys/class/rfkill"),
    from_hardware_key: bool = False,
    proc_input_devices: Path = Path("/proc/bus/input/devices"),
) -> dict[str, Any]:
    """True toggle for Airplane Mode (Wi-Fi + Bluetooth), cooperating with kernel rfkill-input."""
    rfkill = shutil.which("rfkill")
    if not rfkill:
        return {"ok": False, "error": "rfkill not installed"}

    if from_hardware_key and kernel_handles_rfkill_key(proc_input_devices):
        # Kernel rfkill-input already toggled all radios when KEY_RFKILL was pressed.
        # Wait briefly for the kernel workqueue to finish, then report the resulting state.
        import time

        time.sleep(0.15)
        soft_states = read_rfkill_soft_states(rfkill_sysfs)
        airplane = bool(soft_states) and all(soft_states)
        if airplane:
            send_toast("Mode Avion activé", "Wi-Fi & Bluetooth coupés", "airplanemode_active", "warn")
        else:
            send_toast("Mode Avion désactivé", "Wi-Fi & Bluetooth rétablis", "airplanemode_inactive", "info")
        return {"ok": True, "airplane": airplane, "handled_by_kernel": True}

    soft_states = read_rfkill_soft_states(rfkill_sysfs)
    all_blocked = bool(soft_states) and all(soft_states)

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
        return toggle_airplane_mode(from_hardware_key=False)

    if action == "airplane-key":
        return toggle_airplane_mode(from_hardware_key=True)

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
            bind_action = "airplane-key" if (action == "airplane" and key_s == "XF86RFKill") else action
            opts = f'{{ locked = {"true" if locked else "false"}, description = "ControlCenter: {desc}" }}'
            lines.append(f'hl.bind("{key_s}", hl.dsp.exec_cmd("{cli_bin} hotkey {bind_action}"), {opts})')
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
