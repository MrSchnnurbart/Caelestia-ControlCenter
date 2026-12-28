"""Unit tests for ASUS TUF F16 hardware abstraction (sysfs / procfs mock)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from caelestia_cc.hardware import HardwareBackend, parse_hex_color, validate_curve


def create_mock_tuf_sysfs(root: Path) -> tuple[Path, Path]:
    """Create a realistic mock sysfs + procfs mirroring ASUS TUF Gaming F16 FX607VUR."""
    sysfs = root / "sys"
    proc = root / "proc"

    # DMI
    dmi = sysfs / "class/dmi/id"
    dmi.mkdir(parents=True)
    (dmi / "product_name").write_text("ASUS TUF Gaming F16 FX607VUR_TUF607VU\n")
    (dmi / "board_name").write_text("FX607VUR\n")

    # Platform profile
    acpi = sysfs / "firmware/acpi"
    acpi.mkdir(parents=True)
    (acpi / "platform_profile_choices").write_text("quiet balanced performance\n")
    (acpi / "platform_profile").write_text("balanced\n")

    # hwmon: asus (RPM)
    hw_asus = sysfs / "class/hwmon/hwmon7"
    hw_asus.mkdir(parents=True)
    (hw_asus / "name").write_text("asus\n")
    (hw_asus / "fan1_input").write_text("2300\n")
    (hw_asus / "fan1_label").write_text("cpu_fan\n")
    (hw_asus / "fan2_input").write_text("2500\n")
    (hw_asus / "fan2_label").write_text("gpu_fan\n")

    # hwmon: asus_custom_fan_curve
    hw_curve = sysfs / "class/hwmon/hwmon8"
    hw_curve.mkdir(parents=True)
    (hw_curve / "name").write_text("asus_custom_fan_curve\n")
    (hw_curve / "pwm1_enable").write_text("2\n")
    (hw_curve / "pwm2_enable").write_text("2\n")
    temps = [50, 65, 69, 73, 77, 81, 96, 97]
    pwms = [2, 17, 30, 48, 76, 104, 130, 255]
    for ch in (1, 2):
        for idx, (t, p) in enumerate(zip(temps, pwms), start=1):
            (hw_curve / f"pwm{ch}_auto_point{idx}_temp").write_text(f"{t}\n")
            (hw_curve / f"pwm{ch}_auto_point{idx}_pwm").write_text(f"{p}\n")

    # hwmon: coretemp, nvme, spd5118
    hw_cpu = sysfs / "class/hwmon/hwmon9"
    hw_cpu.mkdir(parents=True)
    (hw_cpu / "name").write_text("coretemp\n")
    (hw_cpu / "temp1_label").write_text("Package id 0\n")
    (hw_cpu / "temp1_input").write_text("54000\n")

    hw_nvme = sysfs / "class/hwmon/hwmon4"
    hw_nvme.mkdir(parents=True)
    (hw_nvme / "name").write_text("nvme\n")
    (hw_nvme / "temp1_input").write_text("36500\n")

    hw_ram = sysfs / "class/hwmon/hwmon5"
    hw_ram.mkdir(parents=True)
    (hw_ram / "name").write_text("spd5118\n")
    (hw_ram / "temp1_input").write_text("41250\n")

    # Keyboard backlight + RGB
    kbd = sysfs / "class/leds/asus::kbd_backlight"
    kbd.mkdir(parents=True)
    (kbd / "brightness").write_text("2\n")
    (kbd / "max_brightness").write_text("3\n")
    (kbd / "kbd_rgb_mode").write_text("")
    (kbd / "kbd_rgb_state").write_text("")

    # Battery BAT0
    bat = sysfs / "class/power_supply/BAT0"
    bat.mkdir(parents=True)
    (bat / "capacity").write_text("72\n")
    (bat / "status").write_text("Discharging\n")
    (bat / "power_now").write_text("14500000\n")
    (bat / "voltage_now").write_text("15200000\n")
    (bat / "energy_full").write_text("55000000\n")
    (bat / "energy_full_design").write_text("56000000\n")
    (bat / "charge_control_end_threshold").write_text("80\n")
    (bat / "cycle_count").write_text("12\n")
    (bat / "model_name").write_text("G513-36\n")

    # asus-armoury panel_overdrive
    po = sysfs / "class/firmware-attributes/asus-armoury/attributes/panel_overdrive"
    po.mkdir(parents=True)
    (po / "current_value").write_text("0\n")

    # procfs
    (proc / "sys/kernel").mkdir(parents=True)
    (proc / "sys/kernel/osrelease").write_text("7.3.11-arch1-2\n")
    (proc / "stat").write_text("cpu  1000 0 500 8500 0 0 0 0 0 0\n")
    (proc / "meminfo").write_text("MemTotal:       16384000 kB\nMemAvailable:    8192000 kB\n")

    return sysfs, proc


class TestHardwareBackend(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.sysfs, self.proc = create_mock_tuf_sysfs(Path(self.tmp.name))
        self.hw = HardwareBackend(sysfs_root=self.sysfs, proc_root=self.proc)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_telemetry_reads_all_sensors(self) -> None:
        t = self.hw.read_telemetry()
        self.assertEqual(t["temps"]["cpu"], 54.0)
        self.assertEqual(t["temps"]["nvme"], 36.5)
        self.assertEqual(t["temps"]["ram"], 41.2)
        self.assertEqual(t["fans"]["cpu_rpm"], 2300)
        self.assertEqual(t["fans"]["gpu_rpm"], 2500)
        self.assertEqual(t["fans"]["platform_profile"], "balanced")
        self.assertEqual(t["battery"]["capacity"], 72)
        self.assertEqual(t["battery"]["charge_limit"], 80)
        self.assertAlmostEqual(t["battery"]["power_w"], 14.5)
        self.assertFalse(t["display"]["panel_overdrive"])
        self.assertTrue(t["display"]["panel_overdrive_supported"])
        self.assertEqual(t["kbd"]["brightness"], 2)
        self.assertTrue(t["kbd"]["rgb_supported"])

    def test_curve_validation_enforces_monotonicity_and_safety(self) -> None:
        unsafe = [
            {"temp": 55, "pwm": 50},
            {"temp": 50, "pwm": 30},  # non-monotonic -> clamped up
            {"temp": 60, "pwm": 40},
            {"temp": 70, "pwm": 40},
            {"temp": 80, "pwm": 40},
            {"temp": 85, "pwm": 40},
            {"temp": 90, "pwm": 40},
            {"temp": 95, "pwm": 20},  # unsafe low fan at 95°C -> raised to >= 180
        ]
        cleaned = validate_curve(unsafe)
        self.assertEqual(len(cleaned), 8)
        for i in range(1, 8):
            self.assertGreaterEqual(cleaned[i]["temp"], cleaned[i - 1]["temp"])
            self.assertGreaterEqual(cleaned[i]["pwm"], cleaned[i - 1]["pwm"])
        self.assertGreaterEqual(cleaned[-1]["pwm"], 180)

    def test_apply_fan_profile_writes_platform_and_curves(self) -> None:
        curve = [{"temp": 40 + i * 7, "pwm": 25 + i * 32} for i in range(8)]
        self.hw.apply_fan_profile("performance", True, cpu_curve=curve, gpu_curve=curve)

        self.assertEqual((self.sysfs / "firmware/acpi/platform_profile").read_text().strip(), "performance")
        hw_curve = self.sysfs / "class/hwmon/hwmon8"
        self.assertEqual((hw_curve / "pwm1_enable").read_text().strip(), "1")
        self.assertEqual((hw_curve / "pwm2_enable").read_text().strip(), "1")
        self.assertEqual((hw_curve / "pwm1_auto_point1_temp").read_text().strip(), "40")
        self.assertEqual((hw_curve / "pwm1_auto_point8_pwm").read_text().strip(), "249")

        # Switching to auto resets pwm_enable to 2
        self.hw.apply_fan_profile("balanced", False)
        self.assertEqual((hw_curve / "pwm1_enable").read_text().strip(), "2")
        self.assertEqual((hw_curve / "pwm2_enable").read_text().strip(), "2")

    def test_rgb_writes_volatile_and_persistent_modes(self) -> None:
        r, g, b = parse_hex_color("#f3b6c7")
        self.hw.set_kbd_rgb_mode("static", r, g, b, speed="medium", persist_nvram=False)
        self.assertEqual((self.sysfs / "class/leds/asus::kbd_backlight/kbd_rgb_mode").read_text().strip(), "0 0 243 182 199 1")

        self.hw.set_kbd_rgb_mode("strobe", 255, 0, 128, speed="fast", persist_nvram=True)
        self.assertEqual((self.sysfs / "class/leds/asus::kbd_backlight/kbd_rgb_mode").read_text().strip(), "1 10 255 0 128 2")

        self.hw.set_kbd_rgb_state(boot=True, awake=True, sleep=False, shutdown=False)
        self.assertEqual((self.sysfs / "class/leds/asus::kbd_backlight/kbd_rgb_state").read_text().strip(), "1 1 1 0 0")

        self.assertEqual(self.hw.set_kbd_brightness(99), 3)
        self.assertEqual((self.sysfs / "class/leds/asus::kbd_backlight/brightness").read_text().strip(), "3")

    def test_battery_and_overdrive(self) -> None:
        self.assertEqual(self.hw.set_battery_limit(60), 60)
        self.assertEqual(self.hw.get_battery_limit(), 60)
        self.assertEqual(self.hw.set_battery_limit(10), 40)  # clamped to min 40%

        self.assertTrue(self.hw.set_panel_overdrive(True))
        self.assertTrue(self.hw.get_panel_overdrive())


if __name__ == "__main__":
    unittest.main()
