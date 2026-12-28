"""Hardware abstraction for ASUS TUF F16 (asus-nb-wmi, asus_custom_fan_curve, asus-armoury, BAT0)."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Any

from .constants import RGB_HW_MODES, RGB_SPEEDS

log = logging.getLogger(__name__)


def parse_hex_color(color: str) -> tuple[int, int, int]:
    """Parse '#RRGGBB' or 'RRGGBB' into (r, g, b) integers in 0..255."""
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color: {color!r}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def format_hex_color(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, int(r))):02x}{max(0, min(255, int(g))):02x}{max(0, min(255, int(b))):02x}"


def validate_curve(points: list[dict[str, Any]]) -> list[dict[str, int]]:
    """Validate and sanitize an 8-point ASUS custom fan curve.

    Enforces:
    - Exactly 8 points
    - Temperatures in [30, 100] °C, monotonically non-decreasing
    - PWM values in [0, 255], monotonically non-decreasing
    - Thermal safety floor on the final point (>= 180 PWM at >= 90 °C, >= 153 PWM always)
    """
    if not isinstance(points, list) or len(points) != 8:
        raise ValueError("Fan curve must contain exactly 8 points")

    sanitized: list[dict[str, int]] = []
    prev_temp = 30
    prev_pwm = 0
    for idx, pt in enumerate(points):
        raw_temp = int(round(float(pt["temp"])))
        if "pwm" in pt:
            raw_pwm = int(round(float(pt["pwm"])))
        elif "percent" in pt:
            raw_pwm = int(round(float(pt["percent"]) * 255.0 / 100.0))
        else:
            raise ValueError(f"Curve point {idx} missing 'pwm' or 'percent'")

        temp = max(30, min(100, raw_temp))
        pwm = max(0, min(255, raw_pwm))
        if idx > 0:
            temp = max(prev_temp, temp)
            pwm = max(prev_pwm, pwm)
        sanitized.append({"temp": temp, "pwm": pwm})
        prev_temp = temp
        prev_pwm = pwm

    # Thermal safety guard: never allow dangerously low fan speed at high temperature
    min_top_pwm = 180 if sanitized[-1]["temp"] >= 90 else 153
    if sanitized[-1]["pwm"] < min_top_pwm:
        sanitized[-1]["pwm"] = min_top_pwm

    return sanitized


class HardwareBackend:
    """Direct sysfs/procfs hardware controller with injectable roots for unit testing."""

    def __init__(self, sysfs_root: str | Path = "/sys", proc_root: str | Path = "/proc") -> None:
        self.sysfs = Path(sysfs_root)
        self.proc = Path(proc_root)
        self._last_cpu_stat: tuple[int, int] | None = None

    # ------------------------------------------------------------------
    # Low-level sysfs helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _read_text(path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError:
            return None

    @staticmethod
    def _read_int(path: Path) -> int | None:
        raw = HardwareBackend._read_text(path)
        if raw is None:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    @staticmethod
    def _write_text(path: Path, value: str) -> None:
        path.write_text(f"{value}\n", encoding="utf-8")

    def find_hwmons(self, driver_name: str) -> list[Path]:
        hwmon_dir = self.sysfs / "class/hwmon"
        if not hwmon_dir.is_dir():
            return []
        matches: list[Path] = []
        for entry in sorted(hwmon_dir.glob("hwmon*")):
            if self._read_text(entry / "name") == driver_name:
                matches.append(entry)
        return matches

    def find_hwmon(self, driver_name: str) -> Path | None:
        matches = self.find_hwmons(driver_name)
        return matches[0] if matches else None

    def find_battery(self) -> Path | None:
        ps_dir = self.sysfs / "class/power_supply"
        if not ps_dir.is_dir():
            return None
        for entry in sorted(ps_dir.glob("BAT*")):
            if entry.is_dir():
                return entry
        return None

    @property
    def kbd_led_path(self) -> Path:
        return self.sysfs / "class/leds/asus::kbd_backlight"

    @property
    def platform_profile_path(self) -> Path:
        return self.sysfs / "firmware/acpi/platform_profile"

    @property
    def platform_profile_choices_path(self) -> Path:
        return self.sysfs / "firmware/acpi/platform_profile_choices"

    def find_panel_overdrive_path(self) -> Path | None:
        candidates = [
            self.sysfs / "class/firmware-attributes/asus-armoury/attributes/panel_overdrive/current_value",
            self.sysfs / "devices/platform/asus-nb-wmi/panel_od",
        ]
        for path in candidates:
            if path.exists():
                return path
        return None

    # ------------------------------------------------------------------
    # Fans & Platform Profiles
    # ------------------------------------------------------------------
    def get_platform_profile(self) -> str:
        return self._read_text(self.platform_profile_path) or "balanced"

    def get_platform_profile_choices(self) -> list[str]:
        raw = self._read_text(self.platform_profile_choices_path)
        if not raw:
            return ["quiet", "balanced", "performance"]
        return [tok for tok in raw.split() if tok]

    def set_platform_profile(self, profile: str) -> None:
        choices = self.get_platform_profile_choices()
        if profile not in choices:
            raise ValueError(f"Unsupported platform_profile {profile!r}; valid: {choices}")
        if not self.platform_profile_path.exists():
            raise FileNotFoundError(f"Missing {self.platform_profile_path}")
        self._write_text(self.platform_profile_path, profile)

    def read_fan_curves(self) -> dict[str, Any]:
        hwmon = self.find_hwmon("asus_custom_fan_curve")
        if hwmon is None:
            return {
                "supported": False,
                "cpu_enabled": False,
                "gpu_enabled": False,
                "cpu_curve": [],
                "gpu_curve": [],
            }

        def _read_channel(ch: int) -> list[dict[str, int]]:
            pts: list[dict[str, int]] = []
            for idx in range(1, 9):
                t = self._read_int(hwmon / f"pwm{ch}_auto_point{idx}_temp")
                p = self._read_int(hwmon / f"pwm{ch}_auto_point{idx}_pwm")
                if t is None or p is None:
                    return []
                pts.append({"temp": t, "pwm": p})
            return pts

        cpu_en = self._read_int(hwmon / "pwm1_enable")
        gpu_en = self._read_int(hwmon / "pwm2_enable")
        return {
            "supported": True,
            "cpu_enabled": cpu_en == 1,
            "gpu_enabled": gpu_en == 1,
            "cpu_enable_raw": cpu_en,
            "gpu_enable_raw": gpu_en,
            "cpu_curve": _read_channel(1),
            "gpu_curve": _read_channel(2),
        }

    def set_fan_curves(
        self,
        cpu_curve: list[dict[str, Any]] | None = None,
        gpu_curve: list[dict[str, Any]] | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        hwmon = self.find_hwmon("asus_custom_fan_curve")
        if hwmon is None:
            raise FileNotFoundError("asus_custom_fan_curve hwmon not found")

        result: dict[str, Any] = {"enabled": enabled}
        if not enabled:
            for ch in (1, 2):
                en_path = hwmon / f"pwm{ch}_enable"
                if en_path.exists():
                    self._write_text(en_path, "2")
            return result

        if cpu_curve is not None:
            valid_cpu = validate_curve(cpu_curve)
            for idx, pt in enumerate(valid_cpu, start=1):
                self._write_text(hwmon / f"pwm1_auto_point{idx}_temp", str(pt["temp"]))
                self._write_text(hwmon / f"pwm1_auto_point{idx}_pwm", str(pt["pwm"]))
            self._write_text(hwmon / "pwm1_enable", "1")
            result["cpu_curve"] = valid_cpu

        if gpu_curve is not None:
            valid_gpu = validate_curve(gpu_curve)
            for idx, pt in enumerate(valid_gpu, start=1):
                self._write_text(hwmon / f"pwm2_auto_point{idx}_temp", str(pt["temp"]))
                self._write_text(hwmon / f"pwm2_auto_point{idx}_pwm", str(pt["pwm"]))
            self._write_text(hwmon / "pwm2_enable", "1")
            result["gpu_curve"] = valid_gpu

        return result

    def apply_fan_profile(
        self,
        platform_profile: str,
        custom_curve_enabled: bool,
        cpu_curve: list[dict[str, Any]] | None = None,
        gpu_curve: list[dict[str, Any]] | None = None,
    ) -> None:
        """Apply platform profile FIRST, then custom curves (order matters on ASUS firmware)."""
        if self.platform_profile_path.exists():
            self.set_platform_profile(platform_profile)
        hwmon = self.find_hwmon("asus_custom_fan_curve")
        if hwmon is not None:
            if custom_curve_enabled:
                self.set_fan_curves(cpu_curve=cpu_curve, gpu_curve=gpu_curve, enabled=True)
            else:
                self.set_fan_curves(enabled=False)

    # ------------------------------------------------------------------
    # Keyboard RGB & Backlight
    # ------------------------------------------------------------------
    def get_kbd_brightness(self) -> tuple[int, int]:
        cur = self._read_int(self.kbd_led_path / "brightness")
        mx = self._read_int(self.kbd_led_path / "max_brightness")
        return (cur if cur is not None else 0, mx if mx is not None else 3)

    def set_kbd_brightness(self, level: int) -> int:
        _, mx = self.get_kbd_brightness()
        clamped = max(0, min(mx, int(level)))
        path = self.kbd_led_path / "brightness"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}")
        self._write_text(path, str(clamped))
        return clamped

    def set_kbd_rgb_mode(
        self,
        mode: str,
        r: int,
        g: int,
        b: int,
        speed: str = "medium",
        persist_nvram: bool = False,
    ) -> None:
        """Write ASUS TUF WMI RGB mode. Use persist_nvram=False (cmd=0) for software animations."""
        if mode not in RGB_HW_MODES:
            raise ValueError(f"Unsupported hardware RGB mode: {mode!r}")
        if speed not in RGB_SPEEDS:
            raise ValueError(f"Unsupported RGB speed: {speed!r}")
        path = self.kbd_led_path / "kbd_rgb_mode"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}")

        cmd = 1 if persist_nvram else 0
        mode_code = RGB_HW_MODES[mode]
        speed_code = RGB_SPEEDS[speed]
        r_c = max(0, min(255, int(r)))
        g_c = max(0, min(255, int(g)))
        b_c = max(0, min(255, int(b)))
        self._write_text(path, f"{cmd} {mode_code} {r_c} {g_c} {b_c} {speed_code}")

    def set_kbd_rgb_state(
        self,
        boot: bool = True,
        awake: bool = True,
        sleep: bool = False,
        shutdown: bool = False,
    ) -> None:
        path = self.kbd_led_path / "kbd_rgb_state"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}")
        payload = f"1 {int(bool(boot))} {int(bool(awake))} {int(bool(sleep))} {int(bool(shutdown))}"
        self._write_text(path, payload)

    # ------------------------------------------------------------------
    # Battery & Display (Panel Overdrive)
    # ------------------------------------------------------------------
    def get_battery_limit(self) -> int | None:
        bat = self.find_battery()
        if bat is None:
            return None
        return self._read_int(bat / "charge_control_end_threshold")

    def set_battery_limit(self, percent: int) -> int:
        bat = self.find_battery()
        if bat is None:
            raise FileNotFoundError("No battery device found")
        path = bat / "charge_control_end_threshold"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}")
        clamped = max(40, min(100, int(percent)))
        self._write_text(path, str(clamped))
        return clamped

    def get_panel_overdrive(self) -> bool | None:
        path = self.find_panel_overdrive_path()
        if path is None:
            return None
        val = self._read_int(path)
        return None if val is None else (val == 1)

    def set_panel_overdrive(self, enabled: bool) -> bool:
        path = self.find_panel_overdrive_path()
        if path is None:
            raise FileNotFoundError("panel_overdrive attribute not found")
        self._write_text(path, "1" if enabled else "0")
        return bool(enabled)

    # ------------------------------------------------------------------
    # Telemetry & Sensors
    # ------------------------------------------------------------------
    def _read_cpu_usage_pct(self) -> float:
        raw = self._read_text(self.proc / "stat")
        if not raw:
            return 0.0
        first_line = raw.splitlines()[0]
        parts = first_line.split()
        if len(parts) < 5 or parts[0] != "cpu":
            return 0.0
        values = [int(x) for x in parts[1:]]
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        total = sum(values)
        if self._last_cpu_stat is None:
            self._last_cpu_stat = (total, idle)
            return 0.0
        prev_total, prev_idle = self._last_cpu_stat
        self._last_cpu_stat = (total, idle)
        dt = total - prev_total
        di = idle - prev_idle
        if dt <= 0:
            return 0.0
        return round(max(0.0, min(100.0, (1.0 - di / dt) * 100.0)), 1)

    def _read_memory_info(self) -> dict[str, Any]:
        raw = self._read_text(self.proc / "meminfo")
        if not raw:
            return {"used_mb": 0, "total_mb": 0, "usage_pct": 0.0}
        info: dict[str, int] = {}
        for line in raw.splitlines():
            if ":" not in line:
                continue
            k, rest = line.split(":", 1)
            toks = rest.strip().split()
            if toks and toks[0].isdigit():
                info[k] = int(toks[0])
        total_kb = info.get("MemTotal", 0)
        avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
        used_kb = max(0, total_kb - avail_kb)
        pct = round((used_kb / total_kb) * 100.0, 1) if total_kb > 0 else 0.0
        return {
            "used_mb": used_kb // 1024,
            "total_mb": total_kb // 1024,
            "usage_pct": pct,
        }

    def read_cpu_temp(self) -> float | None:
        coretemp = self.find_hwmon("coretemp")
        if coretemp is not None:
            pkg_temp: float | None = None
            max_temp: float | None = None
            for tfile in sorted(coretemp.glob("temp*_input")):
                val = self._read_int(tfile)
                if val is None:
                    continue
                deg = round(val / 1000.0, 1)
                lbl = self._read_text(tfile.with_name(tfile.name.replace("_input", "_label"))) or ""
                if "package" in lbl.lower():
                    pkg_temp = deg
                if max_temp is None or deg > max_temp:
                    max_temp = deg
            if pkg_temp is not None:
                return pkg_temp
            if max_temp is not None:
                return max_temp
        acpitz = self.find_hwmon("acpitz")
        if acpitz is not None:
            val = self._read_int(acpitz / "temp1_input")
            if val is not None:
                return round(val / 1000.0, 1)
        return None

    def _read_gpu_temp(self) -> float | None:
        # Check drm/hwmon (nouveau / amdgpu) first without spawning processes
        for name in ("nouveau", "amdgpu"):
            hw = self.find_hwmon(name)
            if hw is not None:
                val = self._read_int(hw / "temp1_input")
                if val is not None and val > 0:
                    return round(val / 1000.0, 1)
        # Optional fallback to nvidia-smi if proprietary driver is installed
        try:
            proc = subprocess.run(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=1.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return float(proc.stdout.strip().splitlines()[0])
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        return None

    def read_telemetry(self) -> dict[str, Any]:
        # Temperatures
        cpu_temp = self.read_cpu_temp()
        nvme_temp: float | None = None
        nvme_hw = self.find_hwmon("nvme")
        if nvme_hw is not None:
            v = self._read_int(nvme_hw / "temp1_input")
            if v is not None:
                nvme_temp = round(v / 1000.0, 1)

        ram_temps: list[float] = []
        for spd in self.find_hwmons("spd5118"):
            v = self._read_int(spd / "temp1_input")
            if v is not None:
                ram_temps.append(round(v / 1000.0, 1))
        ram_temp = max(ram_temps) if ram_temps else None

        wifi_temp: float | None = None
        wifi_hw = self.find_hwmon("iwlwifi_1")
        if wifi_hw is not None:
            v = self._read_int(wifi_hw / "temp1_input")
            if v is not None:
                wifi_temp = round(v / 1000.0, 1)

        acpi_temp: float | None = None
        acpi_hw = self.find_hwmon("acpitz")
        if acpi_hw is not None:
            v = self._read_int(acpi_hw / "temp1_input")
            if v is not None:
                acpi_temp = round(v / 1000.0, 1)

        gpu_temp = self._read_gpu_temp()

        # Fans
        cpu_fan_rpm = 0
        gpu_fan_rpm = 0
        asus_hw = self.find_hwmon("asus")
        if asus_hw is not None:
            cpu_fan_rpm = self._read_int(asus_hw / "fan1_input") or 0
            gpu_fan_rpm = self._read_int(asus_hw / "fan2_input") or 0

        curves = self.read_fan_curves()

        # Battery
        bat_data: dict[str, Any] = {
            "present": False,
            "capacity": 0,
            "status": "Unknown",
            "power_w": 0.0,
            "voltage_v": 0.0,
            "health_pct": 100.0,
            "charge_limit": 100,
            "cycle_count": 0,
            "model": "",
        }
        bat = self.find_battery()
        if bat is not None:
            energy_full = self._read_int(bat / "energy_full") or 0
            energy_design = self._read_int(bat / "energy_full_design") or 0
            power_uw = self._read_int(bat / "power_now") or 0
            voltage_uv = self._read_int(bat / "voltage_now") or 0
            health = round(min(100.0, (energy_full / energy_design) * 100.0), 1) if energy_design > 0 else 100.0
            bat_data = {
                "present": True,
                "capacity": self._read_int(bat / "capacity") or 0,
                "status": self._read_text(bat / "status") or "Unknown",
                "power_w": round(power_uw / 1_000_000.0, 2),
                "voltage_v": round(voltage_uv / 1_000_000.0, 2),
                "health_pct": health,
                "charge_limit": self._read_int(bat / "charge_control_end_threshold") or 100,
                "cycle_count": self._read_int(bat / "cycle_count") or 0,
                "model": self._read_text(bat / "model_name") or "",
            }

        # Keyboard & Display
        kbd_brightness, kbd_max = self.get_kbd_brightness()
        overdrive = self.get_panel_overdrive()

        # Device metadata
        product_name = self._read_text(self.sysfs / "class/dmi/id/product_name") or "ASUS Laptop"
        board_name = self._read_text(self.sysfs / "class/dmi/id/board_name") or ""
        kernel = self._read_text(self.proc / "sys/kernel/osrelease") or ""

        return {
            "temps": {
                "cpu": cpu_temp,
                "gpu": gpu_temp,
                "nvme": nvme_temp,
                "ram": ram_temp,
                "wifi": wifi_temp,
                "acpi": acpi_temp,
            },
            "fans": {
                "cpu_rpm": cpu_fan_rpm,
                "gpu_rpm": gpu_fan_rpm,
                "curves": curves,
                "platform_profile": self.get_platform_profile(),
                "platform_profile_choices": self.get_platform_profile_choices(),
            },
            "system": {
                "cpu_usage_pct": self._read_cpu_usage_pct(),
                "memory": self._read_memory_info(),
                "product_name": product_name,
                "board_name": board_name,
                "kernel": kernel,
            },
            "battery": bat_data,
            "display": {
                "panel_overdrive": bool(overdrive) if overdrive is not None else False,
                "panel_overdrive_supported": overdrive is not None,
            },
            "kbd": {
                "brightness": kbd_brightness,
                "max_brightness": kbd_max,
                "rgb_supported": (self.kbd_led_path / "kbd_rgb_mode").exists(),
                "rgb_state_supported": (self.kbd_led_path / "kbd_rgb_state").exists(),
            },
        }
