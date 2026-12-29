"""Root systemd daemon (caelestia-controlcenterd) exposing a local JSON-RPC Unix socket."""

from __future__ import annotations

import argparse
import asyncio
import grp
import json
import logging
import os
import signal
import struct
from pathlib import Path
from typing import Any

from . import __version__
from .constants import SOCKET_PATH, SYSTEM_STATE_FILE
from .hardware import HardwareBackend, validate_curve
from .hotkeys import send_toast_to_active_user, toggle_airplane_mode
from .profiles import StateStore
from .rgb_effects import SoftwareRgbEngine

log = logging.getLogger("caelestia_cc.daemon")

_INPUT_EVENT_STRUCT = struct.Struct("llHHi")
_EV_KEY = 1
_KEY_WLAN = 238
_KEY_RFKILL = 247


def is_ite5570_airplane_report(data: bytes) -> bool:
    """Return True if a raw ITE5570 (0B05:19B6) HID report represents an Airplane Mode press.

    Note: On ASUS TUF F16 (FX607VUR), ITE5570's dedicated Wireless Radio Controls device
    has a firmware quirk where pressing Fn+F12 emits Report ID 0x04 with payload 0x00
    (burst of 2-4 packets) instead of 0x01, causing Linux hid-input to ignore it.
    """
    if len(data) < 2:
        return False
    # Dedicated HID Wireless Radio Controls report (Report ID 0x04: 0x01 standard, 0x00 TUF F16 quirk)
    if data[0] == 0x04:
        return True
    # ASUS HID vendor hotkey report (Report ID 0x5a, code 0x88=RFKill or 0x5d/5e/5f=WLAN)
    if data[0] == 0x5A and data[1] in (0x88, 0x5D, 0x5E, 0x5F):
        return True
    return False


class ControlCenterDaemon:
    """Async Unix-socket hardware daemon for ASUS TUF laptops."""

    def __init__(
        self,
        socket_path: Path = SOCKET_PATH,
        state_path: Path = SYSTEM_STATE_FILE,
        hw: HardwareBackend | None = None,
        scheme_path: Path | None = None,
        socket_group: str | None = "wheel",
    ) -> None:
        self.socket_path = Path(socket_path)
        self.hw = hw or HardwareBackend()
        self.store = StateStore(state_path)
        self.rgb_engine = SoftwareRgbEngine(self.hw, scheme_path=scheme_path)
        self.socket_group = socket_group
        self._server: asyncio.AbstractServer | None = None
        self._watcher_task: asyncio.Task[None] | None = None
        self._last_platform_profile: str | None = None
        self._suppress_watch_until: float = 0.0
        self._input_fds: list[int] = []
        self._hidraw_fds: list[int] = []
        self._last_airplane_ts: float = -10.0
        self._airplane_lock_file = self.socket_path.parent / "airplane.lock"

    def _toggle_airplane_debounced(self, source: str = "rpc") -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        now = loop.time()
        if now - self._last_airplane_ts < 0.65:
            log.debug("Debounced duplicate airplane event from %s", source)
            return {"ok": True, "debounced": True}
        self._last_airplane_ts = now
        log.info("Toggling airplane mode (source=%s)", source)
        return toggle_airplane_mode(lock_file=self._airplane_lock_file, debounce_seconds=0.0)

    def _start_input_watchers(self) -> None:
        """Listen directly on ASUS WMI & ITE5570 kernel evdev nodes for KEY_RFKILL / KEY_WLAN."""
        if os.geteuid() != 0:
            return
        loop = asyncio.get_running_loop()
        input_sys = Path("/sys/class/input")
        if not input_sys.is_dir():
            return
        for name_file in sorted(input_sys.glob("event*/device/name")):
            try:
                dev_name = name_file.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if not any(tok in dev_name.lower() for tok in ("asus", "ite5570")):
                continue
            ev_name = name_file.parents[1].name
            dev_node = Path("/dev/input") / ev_name
            try:
                fd = os.open(str(dev_node), os.O_RDONLY | os.O_NONBLOCK)
            except OSError as exc:
                log.debug("Cannot open %s (%s): %s", dev_node, dev_name, exc)
                continue
            self._input_fds.append(fd)
            loop.add_reader(fd, self._on_input_readable, fd, dev_name)
            log.info("Watching hardware hotkeys on %s (%s)", dev_node, dev_name)

        # Also watch /dev/hidraw* for ITE5570 (0B05:19B6) Wireless Radio Controls (Fn+F12)
        hidraw_sys = Path("/sys/class/hidraw")
        if hidraw_sys.is_dir():
            for hr in sorted(hidraw_sys.glob("hidraw*")):
                uevent = hr / "device/uevent"
                if not uevent.is_file():
                    continue
                try:
                    utext = uevent.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if "ITE5570" not in utext and "00000B05:000019B6" not in utext:
                    continue
                dev_node = Path("/dev") / hr.name
                try:
                    fd = os.open(str(dev_node), os.O_RDONLY | os.O_NONBLOCK)
                except OSError as exc:
                    log.debug("Cannot open %s: %s", dev_node, exc)
                    continue
                self._hidraw_fds.append(fd)
                loop.add_reader(fd, self._on_hidraw_readable, fd, hr.name)
                log.info("Watching ASUS ITE5570 HID reports on %s", dev_node)

    def _on_hidraw_readable(self, fd: int, hr_name: str) -> None:
        try:
            data = os.read(fd, 64)
        except (BlockingIOError, OSError):
            return
        if not data:
            return
        log.info("ITE5570 hidraw (%s) report: %s", hr_name, data.hex(" "))
        if is_ite5570_airplane_report(data):
            self._toggle_airplane_debounced(source=f"hidraw:{hr_name}:{data.hex()}")

    def _on_input_readable(self, fd: int, dev_name: str) -> None:
        size = _INPUT_EVENT_STRUCT.size
        try:
            data = os.read(fd, size * 32)
        except BlockingIOError:
            return
        except OSError:
            return
        for off in range(0, len(data) - (len(data) % size), size):
            _sec, _usec, ev_type, code, value = _INPUT_EVENT_STRUCT.unpack_from(data, off)
            if ev_type == _EV_KEY and value == 1:
                if code in (_KEY_RFKILL, _KEY_WLAN):
                    self._toggle_airplane_debounced(source=f"evdev:{dev_name}:{code}")
                else:
                    log.info("ASUS hotkey event: %s keycode=%d", dev_name, code)
            elif ev_type != 0 and "ite5570" in dev_name.lower():
                log.info("ITE5570 raw input event: type=%d code=%d value=%d", ev_type, code, value)

    def _stop_input_watchers(self) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        for fd in self._input_fds + self._hidraw_fds:
            if loop is not None:
                try:
                    loop.remove_reader(fd)
                except Exception:
                    pass
            try:
                os.close(fd)
            except OSError:
                pass
        self._input_fds.clear()
        self._hidraw_fds.clear()

    def _apply_profile_hardware(self, prof: dict[str, Any]) -> None:
        self._suppress_watch_until = asyncio.get_running_loop().time() + 1.0
        self.hw.apply_fan_profile(
            platform_profile=prof["platform_profile"],
            custom_curve_enabled=bool(prof.get("custom_curve_enabled", False)),
            cpu_curve=prof.get("cpu_curve"),
            gpu_curve=prof.get("gpu_curve"),
        )
        self._last_platform_profile = prof["platform_profile"]

    async def _watch_platform_profile_loop(self) -> None:
        """Detect hardware Fn+F5 switches handled directly in kernel by asus-wmi."""
        self._last_platform_profile = self.hw.get_platform_profile()
        try:
            while True:
                await asyncio.sleep(0.25)
                if not self.hw.platform_profile_path.exists():
                    continue
                loop = asyncio.get_running_loop()
                if loop.time() < self._suppress_watch_until:
                    continue
                current = self.hw.get_platform_profile()
                if current and current != self._last_platform_profile:
                    self._last_platform_profile = current
                    log.info("External platform_profile change detected (Fn+F5): %s", current)
                    if current in self.store.state["profiles"]:
                        prof = self.store.set_active_profile(current)
                        # Re-apply custom curve if enabled on that profile (kernel resets pwm_enable on Fn+F5)
                        if prof.get("custom_curve_enabled", False) and self.hw.find_hwmon("asus_custom_fan_curve") is not None:
                            try:
                                self.hw.set_fan_curves(
                                    cpu_curve=prof.get("cpu_curve"),
                                    gpu_curve=prof.get("gpu_curve"),
                                    enabled=True,
                                )
                            except Exception as exc:
                                log.warning("Failed to reapply fan curve after Fn+F5: %s", exc)
                        send_toast_to_active_user(
                            "Profil Ventilateurs (Fn+F5)",
                            f"Actif : {prof['name']}",
                            "mode_fan",
                            "info",
                        )
        except asyncio.CancelledError:
            raise

    async def restore_all(self) -> dict[str, Any]:
        """Re-apply saved fan profile, RGB config, battery threshold, and Panel Overdrive."""
        errors: list[str] = []
        st = self.store.state

        # 1. Fan profile & custom curves
        try:
            prof = self.store.get_profile(st["active_profile"])
            self._apply_profile_hardware(prof)
        except Exception as exc:
            errors.append(f"fans: {exc}")

        # 2. Keyboard RGB brightness, power state & mode
        rgb = st["rgb"]
        try:
            if (self.hw.kbd_led_path / "brightness").exists():
                self.hw.set_kbd_brightness(int(rgb.get("brightness", 2)))
        except Exception as exc:
            errors.append(f"kbd_brightness: {exc}")

        try:
            if (self.hw.kbd_led_path / "kbd_rgb_state").exists():
                ps = rgb.get("power_state", {})
                self.hw.set_kbd_rgb_state(
                    boot=bool(ps.get("boot", True)),
                    awake=bool(ps.get("awake", True)),
                    sleep=bool(ps.get("sleep", False)),
                    shutdown=bool(ps.get("shutdown", False)),
                )
        except Exception as exc:
            errors.append(f"kbd_rgb_state: {exc}")

        try:
            if (self.hw.kbd_led_path / "kbd_rgb_mode").exists():
                await self.rgb_engine.apply(rgb, persist_nvram=False)
        except Exception as exc:
            errors.append(f"kbd_rgb_mode: {exc}")

        # 3. Battery charge limit
        try:
            if self.hw.find_battery() is not None:
                self.hw.set_battery_limit(int(st.get("battery_limit", 80)))
        except Exception as exc:
            errors.append(f"battery_limit: {exc}")

        # 4. Panel Overdrive
        try:
            if self.hw.find_panel_overdrive_path() is not None:
                self.hw.set_panel_overdrive(bool(st.get("panel_overdrive", False)))
        except Exception as exc:
            errors.append(f"panel_overdrive: {exc}")

        return {"restored": len(errors) == 0, "errors": errors}

    async def handle_command(self, req: dict[str, Any]) -> dict[str, Any]:
        cmd = str(req.get("cmd", ""))
        params = req.get("params") or {}

        if cmd == "ping":
            return {"ok": True, "version": __version__}

        if cmd == "get_status":
            telemetry = self.hw.read_telemetry()
            return {
                "ok": True,
                "version": __version__,
                "daemon_connected": True,
                "state": self.store.state,
                "profiles": self.store.list_profiles(),
                "telemetry": telemetry,
            }

        if cmd == "get_telemetry":
            return {"ok": True, "telemetry": self.hw.read_telemetry()}

        if cmd == "set_fan_profile":
            profile_id = str(params["profile_id"])
            prof = self.store.set_active_profile(profile_id)
            self._apply_profile_hardware(prof)
            return {"ok": True, "active_profile": profile_id, "profile": prof}

        if cmd == "cycle_fan_profile":
            prof = self.store.cycle_profile()
            self._apply_profile_hardware(prof)
            return {"ok": True, "active_profile": prof["id"], "profile": prof}

        if cmd == "save_profile":
            prof = self.store.save_profile(
                name=str(params.get("name", "Custom")),
                platform_profile=str(params.get("platform_profile", "balanced")),
                custom_curve_enabled=bool(params.get("custom_curve_enabled", True)),
                cpu_curve=params.get("cpu_curve"),
                gpu_curve=params.get("gpu_curve"),
                profile_id=params.get("profile_id"),
            )
            if params.get("activate", False) or self.store.state["active_profile"] == prof["id"]:
                self.store.set_active_profile(prof["id"])
                self._apply_profile_hardware(prof)
            return {"ok": True, "profile": prof, "profiles": self.store.list_profiles()}

        if cmd == "rename_profile":
            prof = self.store.rename_profile(str(params["profile_id"]), str(params["new_name"]))
            return {"ok": True, "profile": prof, "profiles": self.store.list_profiles()}

        if cmd == "delete_profile":
            pid = str(params["profile_id"])
            self.store.delete_profile(pid)
            active = self.store.get_profile(self.store.state["active_profile"])
            self._apply_profile_hardware(active)
            return {"ok": True, "active_profile": active["id"], "profiles": self.store.list_profiles()}

        if cmd == "reset_profile":
            pid = str(params["profile_id"])
            prof = self.store.reset_builtin_profile(pid)
            if self.store.state["active_profile"] == pid:
                self._apply_profile_hardware(prof)
            return {"ok": True, "profile": prof, "profiles": self.store.list_profiles()}

        if cmd == "set_fan_curves":
            pid = str(params.get("profile_id") or self.store.state["active_profile"])
            prof = self.store.get_profile(pid)
            cpu_c = validate_curve(params["cpu_curve"]) if "cpu_curve" in params else prof["cpu_curve"]
            gpu_c = validate_curve(params["gpu_curve"]) if "gpu_curve" in params else prof["gpu_curve"]
            enabled = bool(params.get("enabled", True))
            updated = self.store.save_profile(
                name=prof["name"],
                platform_profile=prof["platform_profile"],
                custom_curve_enabled=enabled,
                cpu_curve=cpu_c,
                gpu_curve=gpu_c,
                profile_id=pid,
            )
            if self.store.state["active_profile"] == pid:
                self._apply_profile_hardware(updated)
            return {"ok": True, "profile": updated}

        if cmd == "set_rgb":
            rgb = self.store.update_rgb(
                mode=params.get("mode"),
                color=params.get("color"),
                speed=params.get("speed"),
                brightness=params.get("brightness"),
                caelestia_token=params.get("caelestia_token"),
                power_state=params.get("power_state"),
            )
            if params.get("brightness") is not None and (self.hw.kbd_led_path / "brightness").exists():
                self.hw.set_kbd_brightness(int(rgb["brightness"]))
            if params.get("power_state") is not None and (self.hw.kbd_led_path / "kbd_rgb_state").exists():
                ps = rgb["power_state"]
                self.hw.set_kbd_rgb_state(
                    boot=bool(ps.get("boot", True)),
                    awake=bool(ps.get("awake", True)),
                    sleep=bool(ps.get("sleep", False)),
                    shutdown=bool(ps.get("shutdown", False)),
                )
            if (self.hw.kbd_led_path / "kbd_rgb_mode").exists():
                await self.rgb_engine.apply(rgb, persist_nvram=bool(params.get("persist_nvram", False)))
            return {"ok": True, "rgb": rgb}

        if cmd == "cycle_rgb_mode":
            rgb = self.store.cycle_rgb_mode()
            if (self.hw.kbd_led_path / "kbd_rgb_mode").exists():
                await self.rgb_engine.apply(rgb, persist_nvram=False)
            return {"ok": True, "rgb": rgb}

        if cmd == "step_rgb_brightness":
            delta = int(params.get("delta", 1))
            cur, mx = self.hw.get_kbd_brightness()
            new_val = max(0, min(mx, cur + delta))
            if (self.hw.kbd_led_path / "brightness").exists():
                self.hw.set_kbd_brightness(new_val)
            rgb = self.store.update_rgb(brightness=new_val)
            return {"ok": True, "brightness": new_val, "max_brightness": mx, "rgb": rgb}

        if cmd == "set_battery_limit":
            limit = int(params["limit"])
            applied = self.hw.set_battery_limit(limit)
            self.store.set_battery_limit(applied)
            return {"ok": True, "battery_limit": applied}

        if cmd == "set_panel_overdrive":
            enabled = bool(params["enabled"])
            applied = self.hw.set_panel_overdrive(enabled)
            self.store.set_panel_overdrive(applied)
            return {"ok": True, "panel_overdrive": applied}

        if cmd == "update_settings":
            settings = self.store.update_settings(dict(params))
            return {"ok": True, "settings": settings}

        if cmd == "update_hotkeys":
            hotkeys = self.store.update_hotkeys(list(params.get("hotkeys", [])))
            return {"ok": True, "hotkeys": hotkeys}

        if cmd == "restore_all":
            res = await self.restore_all()
            return {"ok": True, **res}

        if cmd == "toggle_airplane":
            return self._toggle_airplane_debounced(source="rpc")

        return {"ok": False, "error": f"Unknown command: {cmd}"}

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            raw = await asyncio.wait_for(reader.readline(), timeout=10.0)
            if not raw:
                return
            try:
                req = json.loads(raw.decode("utf-8"))
                resp = await self.handle_command(req)
            except Exception as exc:
                log.exception("Command error")
                resp = {"ok": False, "error": str(exc)}
            writer.write((json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8"))
            await writer.drain()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    def _configure_socket_permissions(self) -> None:
        try:
            os.chmod(self.socket_path, 0o660)
            if self.socket_group and os.geteuid() == 0:
                gid = grp.getgrnam(self.socket_group).gr_gid
                os.chown(self.socket_path, 0, gid)
        except (OSError, KeyError) as exc:
            log.warning("Could not apply group '%s' to socket: %s", self.socket_group, exc)

    async def start(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self.socket_path.exists():
            self.socket_path.unlink()

        self._server = await asyncio.start_unix_server(self._handle_client, path=str(self.socket_path))
        self._configure_socket_permissions()
        log.info("Listening on %s", self.socket_path)
        res = await self.restore_all()
        if res["errors"]:
            log.warning("Restore completed with warnings: %s", res["errors"])
        self._watcher_task = asyncio.create_task(self._watch_platform_profile_loop())
        self._start_input_watchers()

    async def stop(self) -> None:
        self._stop_input_watchers()
        if self._watcher_task and not self._watcher_task.done():
            self._watcher_task.cancel()
            try:
                await self._watcher_task
            except asyncio.CancelledError:
                pass
            self._watcher_task = None
        await self.rgb_engine.stop()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass

    async def serve_forever(self) -> None:
        await self.start()
        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                pass
        await stop_event.wait()
        await self.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Caelestia ControlCenter hardware daemon")
    parser.add_argument("--socket", type=Path, default=SOCKET_PATH)
    parser.add_argument("--state", type=Path, default=SYSTEM_STATE_FILE)
    parser.add_argument("--group", type=str, default="wheel")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="[%(levelname)s] %(name)s: %(message)s",
    )
    daemon = ControlCenterDaemon(
        socket_path=args.socket,
        state_path=args.state,
        socket_group=args.group,
    )
    asyncio.run(daemon.serve_forever())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
