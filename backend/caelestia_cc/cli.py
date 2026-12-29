"""Unified CLI, QML JSON bridge, hotkey runner, and UI launcher for Caelestia ControlCenter."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .client import ControlCenterClient, DaemonUnavailableError
from .constants import USER_CONFIG_FILE
from .hotkeys import (
    DEFAULT_HOTKEYS,
    handle_hotkey,
    reload_hyprland,
    write_hyprland_binds,
)
from .profiles import StateStore
from .updater import apply_update, check_update, get_git_info


def get_repo_root() -> Path:
    env_root = os.environ.get("CAELESTIA_CC_ROOT")
    if env_root:
        return Path(env_root)
    return Path(__file__).resolve().parents[2]


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False))


def _launch_or_toggle_ui(toggle: bool = False) -> int:
    repo = get_repo_root()
    shell_qml = repo / "ui/shell.qml"
    if not shell_qml.is_file():
        print(f"UI entrypoint not found: {shell_qml}", file=sys.stderr)
        return 1

    qs_bin = shutil.which("qs") or shutil.which("quickshell")
    if not qs_bin:
        print("quickshell (qs) is not installed.", file=sys.stderr)
        return 1

    # Check if an instance for this shell.qml is already running
    if toggle:
        try:
            proc = subprocess.run(
                ["pgrep", "-f", str(shell_qml)],
                capture_output=True,
                text=True,
                check=False,
            )
            pids = [p.strip() for p in proc.stdout.splitlines() if p.strip().isdigit()]
            if pids:
                for pid in pids:
                    subprocess.run(["kill", pid], check=False)
                return 0
        except OSError:
            pass

    env = os.environ.copy()
    env["CAELESTIA_CC_ROOT"] = str(repo)
    env["PYTHONPATH"] = f"{repo / 'backend'}:{env.get('PYTHONPATH', '')}".rstrip(":")
    subprocess.Popen(
        [qs_bin, "-p", str(shell_qml)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return 0


def _handle_rpc_command(client: ControlCenterClient, payload_str: str) -> int:
    """Single JSON-RPC bridge called by QML Backend.qml."""
    try:
        req = json.loads(payload_str)
    except json.JSONDecodeError as exc:
        _print_json({"ok": False, "error": f"Invalid JSON: {exc}"})
        return 1

    cmd = str(req.get("cmd", ""))
    params = req.get("params") or {}

    if cmd == "get_status":
        _print_json(client.get_status_with_fallback())
        return 0

    if cmd == "get_git_info":
        _print_json({"ok": True, **get_git_info(get_repo_root())})
        return 0

    if cmd == "check_update":
        _print_json(check_update(get_repo_root()))
        return 0

    if cmd == "apply_update":
        _print_json(apply_update(get_repo_root()))
        return 0

    if cmd == "update_settings":
        user_store = StateStore(USER_CONFIG_FILE)
        settings = user_store.update_settings(dict(params))
        try:
            client.request("update_settings", settings)
        except DaemonUnavailableError:
            pass
        _print_json({"ok": True, "settings": settings})
        return 0

    if cmd == "update_hotkeys":
        hotkeys = params.get("hotkeys") or DEFAULT_HOTKEYS
        user_store = StateStore(USER_CONFIG_FILE)
        saved = user_store.update_hotkeys(list(hotkeys))
        try:
            client.request("update_hotkeys", {"hotkeys": saved})
        except DaemonUnavailableError:
            pass
        binds_path = write_hyprland_binds(saved)
        reloaded = reload_hyprland() if params.get("reload_hyprland", True) else False
        _print_json({"ok": True, "hotkeys": saved, "binds_file": str(binds_path), "reloaded": reloaded})
        return 0

    if cmd == "test_hotkey":
        action = str(params.get("action", ""))
        res = handle_hotkey(action, client, repo_root=get_repo_root())
        _print_json(res)
        return 0

    # Hardware-mutating commands go to the root daemon, with local preview fallback
    try:
        resp = client.request(cmd, params)
        _print_json(resp)
        return 0 if resp.get("ok") else 1
    except DaemonUnavailableError as exc:
        # Persist custom profile / preference edits locally so UI stays responsive before install.sh
        user_store = StateStore(USER_CONFIG_FILE)
        if cmd == "save_profile":
            prof = user_store.save_profile(
                name=str(params.get("name", "Custom")),
                platform_profile=str(params.get("platform_profile", "balanced")),
                custom_curve_enabled=bool(params.get("custom_curve_enabled", True)),
                cpu_curve=params.get("cpu_curve"),
                gpu_curve=params.get("gpu_curve"),
                profile_id=params.get("profile_id"),
            )
            if params.get("activate"):
                user_store.set_active_profile(prof["id"])
            _print_json(
                {
                    "ok": True,
                    "preview_only": True,
                    "warning": "Daemon non démarré : enregistré localement (lancez ./install.sh pour appliquer au matériel).",
                    "profile": prof,
                    "profiles": user_store.list_profiles(),
                }
            )
            return 0
        if cmd == "delete_profile":
            user_store.delete_profile(str(params["profile_id"]))
            _print_json(
                {
                    "ok": True,
                    "preview_only": True,
                    "active_profile": user_store.state["active_profile"],
                    "profiles": user_store.list_profiles(),
                }
            )
            return 0
        if cmd == "rename_profile":
            prof = user_store.rename_profile(str(params["profile_id"]), str(params["new_name"]))
            _print_json({"ok": True, "preview_only": True, "profile": prof, "profiles": user_store.list_profiles()})
            return 0
        _print_json({"ok": False, "daemon_connected": False, "error": str(exc)})
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="caelestia-cc",
        description="Caelestia ControlCenter — ASUS hardware control for Caelestia Shell",
    )
    parser.add_argument("-v", "--version", action="version", version=f"Caelestia ControlCenter {__version__}")
    sub = parser.add_subparsers(dest="command")

    # ui
    p_ui = sub.add_parser("ui", help="Launch or toggle the Quickshell GUI")
    p_ui.add_argument("--toggle", action="store_true", help="Close window if already open")

    # status
    p_status = sub.add_parser("status", help="Show hardware telemetry and current settings")
    p_status.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # rpc (internal QML bridge)
    p_rpc = sub.add_parser("rpc", help="Execute a JSON-RPC command (used by the QML frontend)")
    p_rpc.add_argument("payload", help="JSON request string")

    # fan
    p_fan = sub.add_parser("fan", help="Control fan profiles")
    p_fan.add_argument("action", choices=["set", "cycle", "list"])
    p_fan.add_argument("profile", nargs="?", help="Profile id (auto, quiet, balanced, performance, or custom)")

    # rgb
    p_rgb = sub.add_parser("rgb", help="Control keyboard RGB lighting")
    p_rgb.add_argument("--mode", help="Mode: static, breathing, color_cycle, strobe, caelestia_sync, temp_reactive, rainbow_smooth")
    p_rgb.add_argument("--color", help="Hex color (#RRGGBB)")
    p_rgb.add_argument("--speed", choices=["slow", "medium", "fast"])
    p_rgb.add_argument("--brightness", type=int, choices=[0, 1, 2, 3])
    p_rgb.add_argument("--cycle", action="store_true", help="Cycle to next RGB mode")
    p_rgb.add_argument("--save", action="store_true", help="Persist hardware mode to NVRAM (cmd=1)")

    # battery
    p_bat = sub.add_parser("battery", help="Set battery charge limit (40-100%%)")
    p_bat.add_argument("limit", type=int, help="Maximum charge percentage (40-100)")

    # display
    p_disp = sub.add_parser("display", help="Control ASUS display Panel Overdrive")
    p_disp.add_argument("overdrive", choices=["on", "off"])

    # hotkey
    p_hk = sub.add_parser("hotkey", help="Trigger a special/FN hotkey action")
    p_hk.add_argument(
        "action",
        choices=["armoury", "aura", "fan", "kbd-up", "kbd-down", "touchpad", "screenshot", "airplane", "airplane-key", "display"],
    )

    # sync-binds
    sub.add_parser("sync-binds", help="Regenerate ~/.config/caelestia/control-center-binds.lua")

    # restore
    sub.add_parser("restore", help="Re-apply saved hardware profile (used after boot/resume)")

    # update
    p_upd = sub.add_parser("update", help="Check or apply Git updates")
    p_upd.add_argument("--check", action="store_true", help="Only check for updates")
    p_upd.add_argument("--auto", action="store_true", help="Run silently according to user auto-update setting")
    p_upd.add_argument("--json", action="store_true", help="Output JSON")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    client = ControlCenterClient()

    if args.command is None:
        return _launch_or_toggle_ui(toggle=False)

    if args.command == "ui":
        return _launch_or_toggle_ui(toggle=args.toggle)

    if args.command == "rpc":
        return _handle_rpc_command(client, args.payload)

    if args.command == "status":
        status = client.get_status_with_fallback()
        if args.json:
            _print_json(status)
        else:
            t = status["telemetry"]
            print(f"Caelestia ControlCenter v{status['version']} (daemon: {'ON' if status['daemon_connected'] else 'OFF'})")
            print(f"  Device:   {t['system']['product_name']} ({t['system']['kernel']})")
            print(f"  Profile:  {status['state']['active_profile']} (ACPI: {t['fans']['platform_profile']})")
            print(f"  Temps:    CPU {t['temps']['cpu']}°C | NVMe {t['temps']['nvme']}°C | RAM {t['temps']['ram']}°C")
            print(f"  Fans:     CPU {t['fans']['cpu_rpm']} RPM | GPU {t['fans']['gpu_rpm']} RPM")
            print(f"  Keyboard: mode={status['state']['rgb']['mode']} color={status['state']['rgb']['color']} brightness={t['kbd']['brightness']}/{t['kbd']['max_brightness']}")
            print(f"  Battery:  {t['battery']['capacity']}% ({t['battery']['status']}, {t['battery']['power_w']} W, limit {t['battery']['charge_limit']}%)")
            print(f"  Display:  Panel Overdrive = {'ON' if t['display']['panel_overdrive'] else 'OFF'}")
        return 0

    if args.command == "fan":
        if args.action == "list":
            st = client.get_status_with_fallback()
            for prof in st["profiles"]:
                mark = "*" if prof["id"] == st["state"]["active_profile"] else " "
                print(f"{mark} {prof['id']:15s} {prof['name']} ({prof['platform_profile']})")
            return 0
        try:
            if args.action == "cycle":
                resp = client.request("cycle_fan_profile")
            else:
                if not args.profile:
                    print("Missing profile id", file=sys.stderr)
                    return 2
                resp = client.request("set_fan_profile", {"profile_id": args.profile})
            _print_json(resp)
            return 0 if resp.get("ok") else 1
        except DaemonUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    if args.command == "rgb":
        try:
            if args.cycle:
                resp = client.request("cycle_rgb_mode")
            else:
                params: dict[str, Any] = {"persist_nvram": bool(args.save)}
                if args.mode is not None:
                    params["mode"] = args.mode
                if args.color is not None:
                    params["color"] = args.color
                if args.speed is not None:
                    params["speed"] = args.speed
                if args.brightness is not None:
                    params["brightness"] = args.brightness
                resp = client.request("set_rgb", params)
            _print_json(resp)
            return 0 if resp.get("ok") else 1
        except DaemonUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    if args.command == "battery":
        try:
            resp = client.request("set_battery_limit", {"limit": args.limit})
            _print_json(resp)
            return 0 if resp.get("ok") else 1
        except DaemonUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    if args.command == "display":
        try:
            resp = client.request("set_panel_overdrive", {"enabled": args.overdrive == "on"})
            _print_json(resp)
            return 0 if resp.get("ok") else 1
        except DaemonUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    if args.command == "hotkey":
        res = handle_hotkey(args.action, client, repo_root=get_repo_root())
        if not res.get("ok"):
            print(res.get("error", "Hotkey error"), file=sys.stderr)
            return 1
        return 0

    if args.command == "sync-binds":
        store = StateStore(USER_CONFIG_FILE)
        path = write_hyprland_binds(store.state["hotkeys"])
        print(f"Wrote {path}")
        return 0

    if args.command == "restore":
        try:
            resp = client.request("restore_all")
            _print_json(resp)
            return 0 if resp.get("ok") else 1
        except DaemonUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    if args.command == "update":
        repo = get_repo_root()
        if args.auto:
            store = StateStore(USER_CONFIG_FILE)
            silent = bool(store.state.get("settings", {}).get("auto_update_silent", False))
            info = check_update(repo)
            if info.get("ok") and info.get("update_available"):
                if silent:
                    res = apply_update(repo)
                    from .hotkeys import send_toast

                    if res.get("ok"):
                        send_toast("Caelestia ControlCenter", f"Mis à jour vers v{res.get('version', '?')}", "system_update_alt", "success")
                else:
                    from .hotkeys import send_toast

                    send_toast(
                        "Mise à jour disponible",
                        f"{info.get('behind', 1)} nouveau(x) commit(s) — ouvrez ControlCenter pour mettre à jour",
                        "system_update_alt",
                        "info",
                    )
            if args.json:
                _print_json(info)
            return 0

        res = check_update(repo) if args.check else apply_update(repo)
        if args.json:
            _print_json(res)
        else:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
