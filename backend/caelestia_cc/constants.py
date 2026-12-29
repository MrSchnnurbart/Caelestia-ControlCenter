"""Shared constants, defaults, and hardware protocol mappings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

APP_NAME = "Caelestia ControlCenter"
APP_ID = "caelestia-controlcenter"
REPO_URL = "https://github.com/MrSchnnurbart/Caelestia-ControlCenter.git"

SOCKET_DIR = Path(os.environ.get("CAELESTIA_CC_RUN_DIR", "/run/caelestia-controlcenter"))
SOCKET_PATH = Path(os.environ.get("CAELESTIA_CC_SOCKET", str(SOCKET_DIR / "daemon.sock")))

SYSTEM_CONFIG_DIR = Path(os.environ.get("CAELESTIA_CC_SYS_CONFIG_DIR", "/etc/caelestia-controlcenter"))
SYSTEM_STATE_FILE = SYSTEM_CONFIG_DIR / "state.json"

USER_CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "caelestia"
USER_CONFIG_FILE = USER_CONFIG_DIR / "control-center.json"
HYPR_BINDS_FILE = USER_CONFIG_DIR / "control-center-binds.lua"
HYPR_USER_FILE = USER_CONFIG_DIR / "hypr-user.lua"

CAELESTIA_STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "caelestia"
CAELESTIA_SCHEME_FILE = CAELESTIA_STATE_DIR / "scheme.json"

# Linux asus-wmi kbd_rgb_mode protocol:
# echo "<cmd> <mode> <r> <g> <b> <speed>" > /sys/class/leds/asus::kbd_backlight/kbd_rgb_mode
# cmd: 0 = apply volatile (RAM only, safe for software animations), 1 = save to NVRAM/EEPROM
# speed: 0 = slow (0xe1), 1 = medium (0xeb), 2 = fast (0xf5)
RGB_HW_MODES: dict[str, int] = {
    "static": 0,
    "breathing": 1,
    "color_cycle": 2,
    "strobe": 10,
}

RGB_SW_MODES: tuple[str, ...] = (
    "caelestia_sync",
    "temp_reactive",
    "rainbow_smooth",
)

ALL_RGB_MODES: tuple[str, ...] = (
    "static",
    "breathing",
    "color_cycle",
    "strobe",
    "caelestia_sync",
    "temp_reactive",
    "rainbow_smooth",
)

RGB_SPEEDS: dict[str, int] = {
    "slow": 0,
    "medium": 1,
    "fast": 2,
}

# Safe 8-point curves (temp in °C, pwm in 0..255) tuned for ASUS TUF Gaming F16 (FX607VUR)
DEFAULT_CPU_CURVE_BALANCED: list[dict[str, int]] = [
    {"temp": 45, "pwm": 15},
    {"temp": 55, "pwm": 35},
    {"temp": 63, "pwm": 62},
    {"temp": 70, "pwm": 95},
    {"temp": 76, "pwm": 132},
    {"temp": 82, "pwm": 175},
    {"temp": 88, "pwm": 218},
    {"temp": 95, "pwm": 255},
]

DEFAULT_GPU_CURVE_BALANCED: list[dict[str, int]] = [
    {"temp": 45, "pwm": 10},
    {"temp": 55, "pwm": 30},
    {"temp": 63, "pwm": 55},
    {"temp": 70, "pwm": 88},
    {"temp": 76, "pwm": 124},
    {"temp": 82, "pwm": 168},
    {"temp": 88, "pwm": 212},
    {"temp": 95, "pwm": 255},
]

DEFAULT_CPU_CURVE_QUIET: list[dict[str, int]] = [
    {"temp": 50, "pwm": 0},
    {"temp": 60, "pwm": 18},
    {"temp": 68, "pwm": 38},
    {"temp": 74, "pwm": 64},
    {"temp": 80, "pwm": 96},
    {"temp": 86, "pwm": 135},
    {"temp": 91, "pwm": 185},
    {"temp": 96, "pwm": 235},
]

DEFAULT_GPU_CURVE_QUIET: list[dict[str, int]] = [
    {"temp": 50, "pwm": 0},
    {"temp": 60, "pwm": 14},
    {"temp": 68, "pwm": 32},
    {"temp": 74, "pwm": 56},
    {"temp": 80, "pwm": 88},
    {"temp": 86, "pwm": 128},
    {"temp": 91, "pwm": 178},
    {"temp": 96, "pwm": 230},
]

DEFAULT_CPU_CURVE_PERFORMANCE: list[dict[str, int]] = [
    {"temp": 40, "pwm": 45},
    {"temp": 50, "pwm": 78},
    {"temp": 58, "pwm": 112},
    {"temp": 65, "pwm": 148},
    {"temp": 72, "pwm": 185},
    {"temp": 78, "pwm": 215},
    {"temp": 84, "pwm": 240},
    {"temp": 90, "pwm": 255},
]

DEFAULT_GPU_CURVE_PERFORMANCE: list[dict[str, int]] = [
    {"temp": 40, "pwm": 40},
    {"temp": 50, "pwm": 72},
    {"temp": 58, "pwm": 106},
    {"temp": 65, "pwm": 142},
    {"temp": 72, "pwm": 178},
    {"temp": 78, "pwm": 210},
    {"temp": 84, "pwm": 238},
    {"temp": 90, "pwm": 255},
]

BUILTIN_PROFILES: dict[str, dict[str, Any]] = {
    "auto": {
        "id": "auto",
        "name": "Auto",
        "builtin": True,
        "platform_profile": "balanced",
        "custom_curve_enabled": False,
        "cpu_curve": DEFAULT_CPU_CURVE_BALANCED,
        "gpu_curve": DEFAULT_GPU_CURVE_BALANCED,
    },
    "quiet": {
        "id": "quiet",
        "name": "Silencieux",
        "builtin": True,
        "platform_profile": "quiet",
        "custom_curve_enabled": True,
        "cpu_curve": DEFAULT_CPU_CURVE_QUIET,
        "gpu_curve": DEFAULT_GPU_CURVE_QUIET,
    },
    "balanced": {
        "id": "balanced",
        "name": "Équilibré",
        "builtin": True,
        "platform_profile": "balanced",
        "custom_curve_enabled": True,
        "cpu_curve": DEFAULT_CPU_CURVE_BALANCED,
        "gpu_curve": DEFAULT_GPU_CURVE_BALANCED,
    },
    "performance": {
        "id": "performance",
        "name": "Performance",
        "builtin": True,
        "platform_profile": "performance",
        "custom_curve_enabled": True,
        "cpu_curve": DEFAULT_CPU_CURVE_PERFORMANCE,
        "gpu_curve": DEFAULT_GPU_CURVE_PERFORMANCE,
    },
}

DEFAULT_RGB_STATE: dict[str, Any] = {
    "mode": "caelestia_sync",
    "color": "#f3b6c7",
    "speed": "medium",
    "brightness": 2,
    "caelestia_token": "primary",
    "power_state": {
        "boot": True,
        "awake": True,
        "sleep": False,
        "shutdown": False,
    },
}

DEFAULT_HOTKEYS: list[dict[str, Any]] = [
    {
        "id": "armoury",
        "keys": ["XF86Launch3", "XF86Launch1"],
        "primary_key": "XF86Launch3",
        "label_fr": "Armoury Crate (Ouvrir / Fermer ControlCenter)",
        "label_en": "Armoury Crate (Toggle ControlCenter)",
        "hw_label": "M4 / Armoury Crate",
        "action": "armoury",
        "enabled": True,
        "locked": False,
    },
    {
        "id": "aura",
        "keys": ["XF86Launch4", "XF86KbdLightOnOff"],
        "primary_key": "XF86Launch4",
        "label_fr": "Aura — Changer d'effet RGB clavier",
        "label_en": "Aura — Cycle keyboard RGB effect",
        "hw_label": "Fn + F4 / Aura",
        "action": "aura",
        "enabled": True,
        "locked": True,
    },
    {
        "id": "fan",
        "keys": ["XF86Fn_F5", "XF86Launch2"],
        "primary_key": "XF86Fn_F5",
        "label_fr": "Ventilateurs — Changer de profil (natif + daemon)",
        "label_en": "Fans — Cycle cooling profile (native + daemon)",
        "hw_label": "Fn + F5 / Fan",
        "action": "fan",
        "enabled": True,
        "locked": True,
    },
    {
        "id": "kbd_down",
        "keys": ["XF86KbdBrightnessDown"],
        "primary_key": "XF86KbdBrightnessDown",
        "label_fr": "Luminosité clavier −",
        "label_en": "Keyboard brightness −",
        "hw_label": "Fn + F2",
        "action": "kbd-down",
        "enabled": True,
        "locked": True,
    },
    {
        "id": "kbd_up",
        "keys": ["XF86KbdBrightnessUp"],
        "primary_key": "XF86KbdBrightnessUp",
        "label_fr": "Luminosité clavier +",
        "label_en": "Keyboard brightness +",
        "hw_label": "Fn + F3",
        "action": "kbd-up",
        "enabled": True,
        "locked": True,
    },
    {
        "id": "screenshot",
        "keys": ["XF86SelectiveScreenshot"],
        "primary_key": "XF86SelectiveScreenshot",
        "label_fr": "Capture d'écran sélective",
        "label_en": "Region screenshot",
        "hw_label": "Fn + F6",
        "action": "screenshot",
        "enabled": True,
        "locked": False,
    },
    {
        "id": "display",
        "keys": ["XF86Display"],
        "primary_key": "XF86Display",
        "label_fr": "Basculer le mode multi-écran",
        "label_en": "Cycle multi-display mode",
        "hw_label": "Fn + F9",
        "action": "display",
        "enabled": True,
        "locked": False,
    },
    {
        "id": "touchpad",
        "keys": ["XF86TouchpadToggle"],
        "primary_key": "XF86TouchpadToggle",
        "label_fr": "Activer / Désactiver le touchpad",
        "label_en": "Toggle touchpad",
        "hw_label": "Fn + F10",
        "action": "touchpad",
        "enabled": True,
        "locked": True,
    },
    {
        "id": "airplane",
        "keys": ["XF86RFKill", "code:255", "XF86WLAN"],
        "primary_key": "XF86RFKill",
        "label_fr": "Mode Avion (Wi-Fi + Bluetooth)",
        "label_en": "Airplane Mode (Wi-Fi + Bluetooth)",
        "hw_label": "Fn + F12",
        "action": "airplane",
        "enabled": True,
        "locked": True,
    },
]
