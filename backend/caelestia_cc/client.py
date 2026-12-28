"""Client for caelestia-controlcenterd with graceful local read-only/config fallback."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

from . import __version__
from .constants import SOCKET_PATH, USER_CONFIG_FILE
from .hardware import HardwareBackend
from .profiles import StateStore


class DaemonUnavailableError(RuntimeError):
    """Raised when the root hardware daemon socket is unreachable."""


class ControlCenterClient:
    """Synchronous JSON-RPC client for caelestia-controlcenterd."""

    def __init__(
        self,
        socket_path: Path = SOCKET_PATH,
        user_config_path: Path = USER_CONFIG_FILE,
        timeout: float = 4.0,
    ) -> None:
        self.socket_path = Path(socket_path)
        self.user_config_path = Path(user_config_path)
        self.timeout = timeout

    def is_daemon_running(self) -> bool:
        try:
            resp = self.request("ping")
            return bool(resp.get("ok"))
        except DaemonUnavailableError:
            return False

    def request(self, cmd: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = json.dumps({"cmd": cmd, "params": params or {}}, ensure_ascii=False) + "\n"
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(self.timeout)
                sock.connect(str(self.socket_path))
                sock.sendall(payload.encode("utf-8"))
                chunks: list[bytes] = []
                while True:
                    chunk = sock.recv(65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    if b"\n" in chunk:
                        break
        except OSError as exc:
            raise DaemonUnavailableError(f"Daemon unavailable at {self.socket_path}: {exc}") from exc

        raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
        if not raw:
            raise DaemonUnavailableError("Empty response from daemon")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise DaemonUnavailableError("Invalid response payload")
        return data

    def get_status_with_fallback(self) -> dict[str, Any]:
        """Query daemon; if not running yet, fall back to direct sysfs read + local user config."""
        try:
            resp = self.request("get_status")
            if resp.get("ok"):
                # Merge user-local UI settings & hotkeys so non-root prefs stay in sync
                user_store = StateStore(self.user_config_path)
                resp["state"]["settings"] = user_store.state["settings"]
                resp["state"]["hotkeys"] = user_store.state["hotkeys"]
                return resp
        except DaemonUnavailableError:
            pass

        hw = HardwareBackend()
        telemetry = hw.read_telemetry()
        user_store = StateStore(self.user_config_path)
        st = user_store.state
        # Reflect live hardware values in preview mode
        st["battery_limit"] = telemetry["battery"]["charge_limit"]
        st["panel_overdrive"] = telemetry["display"]["panel_overdrive"]
        st["rgb"]["brightness"] = telemetry["kbd"]["brightness"]
        return {
            "ok": True,
            "version": __version__,
            "daemon_connected": False,
            "state": st,
            "profiles": user_store.list_profiles(),
            "telemetry": telemetry,
        }
