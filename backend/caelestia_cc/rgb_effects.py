"""Asynchronous software RGB effects engine (uses cmd=0 volatile writes to protect EEPROM)."""

from __future__ import annotations

import asyncio
import colorsys
import json
import logging
from pathlib import Path
from typing import Any

from .constants import CAELESTIA_SCHEME_FILE, RGB_HW_MODES
from .hardware import HardwareBackend, parse_hex_color

log = logging.getLogger(__name__)


def discover_caelestia_scheme_path(configured_path: str | Path | None = None) -> Path | None:
    """Locate the active user's Caelestia scheme.json even when running as root."""
    if configured_path:
        p = Path(configured_path)
        if p.is_file():
            return p
    if CAELESTIA_SCHEME_FILE.is_file():
        return CAELESTIA_SCHEME_FILE
    candidates = sorted(
        Path("/home").glob("*/.local/state/caelestia/scheme.json"),
        key=lambda f: f.stat().st_mtime if f.exists() else 0,
        reverse=True,
    )
    return candidates[0] if candidates else None


def read_caelestia_color(token: str = "primary", scheme_path: str | Path | None = None) -> tuple[int, int, int] | None:
    """Read a Material 3 color token from Caelestia Shell's scheme.json."""
    path = discover_caelestia_scheme_path(scheme_path)
    if path is None:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        colours = data.get("colours", {})
        hex_val = colours.get(token) or colours.get("primary")
        if isinstance(hex_val, str):
            return parse_hex_color(hex_val)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        log.debug("Failed to parse Caelestia scheme %s: %s", path, exc)
    return None


def temp_to_rgb(temp_c: float | None) -> tuple[int, int, int]:
    """Map CPU temperature (°C) smoothly from cool cyan/blue -> green -> amber -> crimson."""
    if temp_c is None:
        return (80, 180, 255)
    t = max(35.0, min(95.0, float(temp_c)))
    # Hue: 210° (cool cyan-blue at 35°C) -> 120° (green at 58°C) -> 45° (amber at 76°C) -> 0° (red at 95°C)
    ratio = (t - 35.0) / 60.0
    hue = (1.0 - ratio) * (210.0 / 360.0)
    r, g, b = colorsys.hsv_to_rgb(hue, 0.92, 1.0)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


class SoftwareRgbEngine:
    """Background asyncio task driving software-only ASUS TUF keyboard RGB effects."""

    def __init__(self, hw: HardwareBackend, scheme_path: Path | None = None) -> None:
        self.hw = hw
        self.scheme_path = scheme_path
        self._task: asyncio.Task[None] | None = None
        self._config: dict[str, Any] = {}
        self._last_sent: tuple[int, int, int] | None = None

    @property
    def running_mode(self) -> str | None:
        if self._task and not self._task.done():
            return str(self._config.get("mode", ""))
        return None

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        self._last_sent = None

    async def apply(self, rgb_config: dict[str, Any], persist_nvram: bool = False) -> None:
        """Apply either a native hardware RGB mode or start a software RGB effect loop."""
        await self.stop()
        self._config = dict(rgb_config)
        mode = str(rgb_config.get("mode", "static"))
        speed = str(rgb_config.get("speed", "medium"))
        r, g, b = parse_hex_color(str(rgb_config.get("color", "#f3b6c7")))

        if mode in RGB_HW_MODES:
            self.hw.set_kbd_rgb_mode(mode, r, g, b, speed=speed, persist_nvram=persist_nvram)
            return

        # Software effect modes run in background using cmd=0 (persist_nvram=False)
        self._task = asyncio.create_task(self._run_loop(mode, speed, rgb_config))

    def _send_volatile_static(self, rgb: tuple[int, int, int]) -> None:
        if rgb == self._last_sent:
            return
        try:
            self.hw.set_kbd_rgb_mode("static", rgb[0], rgb[1], rgb[2], speed="medium", persist_nvram=False)
            self._last_sent = rgb
        except OSError as exc:
            log.debug("Volatile RGB write skipped: %s", exc)

    async def _run_loop(self, mode: str, speed: str, cfg: dict[str, Any]) -> None:
        hue = 0.0
        step_map = {"slow": (0.008, 0.22), "medium": (0.018, 0.16), "fast": (0.038, 0.12)}
        hue_step, rainbow_delay = step_map.get(speed, (0.018, 0.16))
        token = str(cfg.get("caelestia_token", "primary"))
        fallback = parse_hex_color(str(cfg.get("color", "#f3b6c7")))

        try:
            while True:
                if mode == "caelestia_sync":
                    color = read_caelestia_color(token, self.scheme_path) or fallback
                    self._send_volatile_static(color)
                    await asyncio.sleep(1.0)
                elif mode == "temp_reactive":
                    temp = self.hw.read_cpu_temp()
                    self._send_volatile_static(temp_to_rgb(temp))
                    await asyncio.sleep(1.0)
                elif mode == "rainbow_smooth":
                    r, g, b = colorsys.hsv_to_rgb(hue, 0.95, 1.0)
                    self._send_volatile_static((int(r * 255), int(g * 255), int(b * 255)))
                    hue = (hue + hue_step) % 1.0
                    await asyncio.sleep(rainbow_delay)
                else:
                    return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("Software RGB loop (%s) stopped: %s", mode, exc)
