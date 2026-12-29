"""Persistent state and custom fan profile store."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .constants import (
    ALL_RGB_MODES,
    BUILTIN_PROFILES,
    DEFAULT_HOTKEYS,
    DEFAULT_RGB_STATE,
    RGB_SPEEDS,
    SYSTEM_STATE_FILE,
    USER_CONFIG_FILE,
)
from .hardware import parse_hex_color, validate_curve


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "custom"


def default_state() -> dict[str, Any]:
    return {
        "active_profile": "auto",
        "profiles": copy.deepcopy(BUILTIN_PROFILES),
        "rgb": copy.deepcopy(DEFAULT_RGB_STATE),
        "battery_limit": 80,
        "panel_overdrive": False,
        "settings": {
            "language": "fr",
            "auto_update_silent": False,
            "check_updates_on_start": True,
        },
        "hotkeys": copy.deepcopy(DEFAULT_HOTKEYS),
    }


class StateStore:
    """Thread/process-safe JSON state store with schema migration and validation."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or SYSTEM_STATE_FILE
        self._state: dict[str, Any] = default_state()
        self.load()

    @property
    def state(self) -> dict[str, Any]:
        return self._state

    def load(self) -> dict[str, Any]:
        base = default_state()
        if self.path.is_file():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._merge(base, loaded)
            except (OSError, json.JSONDecodeError):
                pass
        self._state = base
        return self._state

    def _merge(self, base: dict[str, Any], loaded: dict[str, Any]) -> None:
        if isinstance(loaded.get("active_profile"), str):
            base["active_profile"] = loaded["active_profile"]

        if isinstance(loaded.get("profiles"), dict):
            for pid, prof in loaded["profiles"].items():
                if not isinstance(prof, dict):
                    continue
                if pid in BUILTIN_PROFILES:
                    merged = copy.deepcopy(BUILTIN_PROFILES[pid])
                    # Allow user edits to builtin curves while keeping builtin flag
                    for key in ("cpu_curve", "gpu_curve", "custom_curve_enabled", "platform_profile"):
                        if key in prof:
                            merged[key] = prof[key]
                    base["profiles"][pid] = merged
                else:
                    base["profiles"][pid] = prof

        if base["active_profile"] not in base["profiles"]:
            base["active_profile"] = "auto"

        if isinstance(loaded.get("rgb"), dict):
            rgb = loaded["rgb"]
            for k in ("mode", "color", "speed", "brightness", "caelestia_token"):
                if k in rgb:
                    base["rgb"][k] = rgb[k]
            if isinstance(rgb.get("power_state"), dict):
                base["rgb"]["power_state"].update(rgb["power_state"])

        if isinstance(loaded.get("battery_limit"), int):
            base["battery_limit"] = max(40, min(100, loaded["battery_limit"]))

        if isinstance(loaded.get("panel_overdrive"), bool):
            base["panel_overdrive"] = loaded["panel_overdrive"]

        if isinstance(loaded.get("settings"), dict):
            base["settings"].update(loaded["settings"])

        if isinstance(loaded.get("hotkeys"), list) and loaded["hotkeys"]:
            hotkeys = loaded["hotkeys"]
            # Migrate legacy v1 shifted ASUS TUF keymap (armoury=XF86Launch1, aura=XF86Launch3, fan=XF86Launch4/Prog1)
            by_id = {h.get("id"): h for h in hotkeys if isinstance(h, dict)}
            if (
                by_id.get("armoury", {}).get("primary_key") == "XF86Launch1"
                and by_id.get("aura", {}).get("primary_key") == "XF86Launch3"
            ):
                defaults_by_id = {h["id"]: copy.deepcopy(h) for h in DEFAULT_HOTKEYS}
                for key_id in ("armoury", "aura", "fan"):
                    if key_id in by_id and key_id in defaults_by_id:
                        enabled_prev = by_id[key_id].get("enabled", True)
                        by_id[key_id].update(defaults_by_id[key_id])
                        by_id[key_id]["enabled"] = enabled_prev
            air_keys = by_id.get("airplane", {}).get("keys")
            if air_keys in (["XF86RFKill"], ["XF86RFKill", "XF86WLAN"]):
                by_id["airplane"]["keys"] = ["XF86RFKill", "code:255", "XF86WLAN"]
            base["hotkeys"] = hotkeys

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    # ------------------------------------------------------------------
    # Fan Profile Operations
    # ------------------------------------------------------------------
    def list_profiles(self) -> list[dict[str, Any]]:
        order = ["auto", "quiet", "balanced", "performance"]
        result: list[dict[str, Any]] = []
        for pid in order:
            if pid in self._state["profiles"]:
                result.append(self._state["profiles"][pid])
        for pid, prof in sorted(self._state["profiles"].items()):
            if pid not in order:
                result.append(prof)
        return result

    def get_profile(self, profile_id: str) -> dict[str, Any]:
        if profile_id not in self._state["profiles"]:
            raise KeyError(f"Unknown fan profile: {profile_id!r}")
        return self._state["profiles"][profile_id]

    def set_active_profile(self, profile_id: str) -> dict[str, Any]:
        prof = self.get_profile(profile_id)
        self._state["active_profile"] = profile_id
        self.save()
        return prof

    def save_profile(
        self,
        name: str,
        platform_profile: str = "balanced",
        custom_curve_enabled: bool = True,
        cpu_curve: list[dict[str, Any]] | None = None,
        gpu_curve: list[dict[str, Any]] | None = None,
        profile_id: str | None = None,
    ) -> dict[str, Any]:
        if platform_profile not in ("quiet", "balanced", "performance"):
            raise ValueError(f"Invalid platform_profile: {platform_profile!r}")

        pid = profile_id or _slugify(name)
        if not profile_id:
            # Ensure uniqueness when creating a new custom profile
            base_pid = pid
            suffix = 2
            while pid in self._state["profiles"]:
                pid = f"{base_pid}-{suffix}"
                suffix += 1

        existing = self._state["profiles"].get(pid)
        is_builtin = bool(existing and existing.get("builtin"))
        base_cpu = existing["cpu_curve"] if existing else BUILTIN_PROFILES["balanced"]["cpu_curve"]
        base_gpu = existing["gpu_curve"] if existing else BUILTIN_PROFILES["balanced"]["gpu_curve"]

        profile = {
            "id": pid,
            "name": existing["name"] if is_builtin else name.strip() or pid,
            "builtin": is_builtin,
            "platform_profile": platform_profile,
            "custom_curve_enabled": bool(custom_curve_enabled),
            "cpu_curve": validate_curve(cpu_curve if cpu_curve is not None else base_cpu),
            "gpu_curve": validate_curve(gpu_curve if gpu_curve is not None else base_gpu),
        }
        self._state["profiles"][pid] = profile
        self.save()
        return profile

    def rename_profile(self, profile_id: str, new_name: str) -> dict[str, Any]:
        prof = self.get_profile(profile_id)
        if prof.get("builtin"):
            raise ValueError("Cannot rename a built-in profile")
        cleaned = new_name.strip()
        if not cleaned:
            raise ValueError("Profile name cannot be empty")
        prof["name"] = cleaned
        self.save()
        return prof

    def delete_profile(self, profile_id: str) -> None:
        prof = self.get_profile(profile_id)
        if prof.get("builtin"):
            raise ValueError("Cannot delete a built-in profile")
        del self._state["profiles"][profile_id]
        if self._state["active_profile"] == profile_id:
            self._state["active_profile"] = "auto"
        self.save()

    def reset_builtin_profile(self, profile_id: str) -> dict[str, Any]:
        if profile_id not in BUILTIN_PROFILES:
            raise ValueError(f"{profile_id!r} is not a built-in profile")
        self._state["profiles"][profile_id] = copy.deepcopy(BUILTIN_PROFILES[profile_id])
        self.save()
        return self._state["profiles"][profile_id]

    def cycle_profile(self) -> dict[str, Any]:
        profiles = self.list_profiles()
        ids = [p["id"] for p in profiles]
        cur = self._state["active_profile"]
        next_idx = (ids.index(cur) + 1) % len(ids) if cur in ids else 0
        return self.set_active_profile(ids[next_idx])

    # ------------------------------------------------------------------
    # RGB, Battery, Display, Settings, Hotkeys
    # ------------------------------------------------------------------
    def update_rgb(
        self,
        mode: str | None = None,
        color: str | None = None,
        speed: str | None = None,
        brightness: int | None = None,
        caelestia_token: str | None = None,
        power_state: dict[str, bool] | None = None,
    ) -> dict[str, Any]:
        rgb = self._state["rgb"]
        if mode is not None:
            if mode not in ALL_RGB_MODES:
                raise ValueError(f"Unsupported RGB mode: {mode!r}")
            rgb["mode"] = mode
        if color is not None:
            r, g, b = parse_hex_color(color)
            rgb["color"] = f"#{r:02x}{g:02x}{b:02x}"
        if speed is not None:
            if speed not in RGB_SPEEDS:
                raise ValueError(f"Unsupported RGB speed: {speed!r}")
            rgb["speed"] = speed
        if brightness is not None:
            rgb["brightness"] = max(0, min(3, int(brightness)))
        if caelestia_token is not None:
            rgb["caelestia_token"] = str(caelestia_token)
        if power_state is not None:
            for k in ("boot", "awake", "sleep", "shutdown"):
                if k in power_state:
                    rgb["power_state"][k] = bool(power_state[k])
        self.save()
        return copy.deepcopy(rgb)

    def cycle_rgb_mode(self) -> dict[str, Any]:
        cur = self._state["rgb"].get("mode", "static")
        idx = (ALL_RGB_MODES.index(cur) + 1) % len(ALL_RGB_MODES) if cur in ALL_RGB_MODES else 0
        return self.update_rgb(mode=ALL_RGB_MODES[idx])

    def set_battery_limit(self, limit: int) -> int:
        self._state["battery_limit"] = max(40, min(100, int(limit)))
        self.save()
        return self._state["battery_limit"]

    def set_panel_overdrive(self, enabled: bool) -> bool:
        self._state["panel_overdrive"] = bool(enabled)
        self.save()
        return self._state["panel_overdrive"]

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        allowed = {"language", "auto_update_silent", "check_updates_on_start"}
        for k, v in updates.items():
            if k in allowed:
                self._state["settings"][k] = v
        self.save()
        return copy.deepcopy(self._state["settings"])

    def update_hotkeys(self, hotkeys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self._state["hotkeys"] = hotkeys
        self.save()
        return copy.deepcopy(self._state["hotkeys"])


def load_user_preferences(path: Path | None = None) -> dict[str, Any]:
    """Load user-local UI preferences & hotkeys (writable without root)."""
    target = path or USER_CONFIG_FILE
    store = StateStore(target)
    return store.state
