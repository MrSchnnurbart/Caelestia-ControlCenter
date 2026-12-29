"""Integration tests for StateStore, SoftwareRgbEngine, and ControlCenterDaemon."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from caelestia_cc.daemon import ControlCenterDaemon, is_ite5570_airplane_report
from caelestia_cc.hardware import HardwareBackend
from caelestia_cc.profiles import StateStore
from caelestia_cc.rgb_effects import read_caelestia_color, temp_to_rgb
from tests.test_hardware import create_mock_tuf_sysfs


class TestProfilesAndDaemon(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sysfs, self.proc = create_mock_tuf_sysfs(self.root)
        self.hw = HardwareBackend(sysfs_root=self.sysfs, proc_root=self.proc)
        self.state_file = self.root / "state.json"
        self.scheme_file = self.root / "scheme.json"
        self.scheme_file.write_text(
            json.dumps({"colours": {"primary": "a1b2c3", "secondary": "112233"}}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_custom_profile_crud_and_cycle(self) -> None:
        store = StateStore(self.state_file)
        created = store.save_profile(name="Gaming Silencieux", platform_profile="balanced")
        self.assertEqual(created["id"], "gaming-silencieux")
        self.assertFalse(created["builtin"])

        renamed = store.rename_profile(created["id"], "Jeu Nocturne")
        self.assertEqual(renamed["name"], "Jeu Nocturne")

        # Reload from disk to verify persistence
        reloaded = StateStore(self.state_file)
        self.assertEqual(reloaded.get_profile("gaming-silencieux")["name"], "Jeu Nocturne")

        # Cycle across builtin + custom profiles
        seen = []
        for _ in range(len(reloaded.list_profiles())):
            seen.append(reloaded.cycle_profile()["id"])
        self.assertIn("gaming-silencieux", seen)
        self.assertIn("performance", seen)

        reloaded.delete_profile("gaming-silencieux")
        with self.assertRaises(KeyError):
            reloaded.get_profile("gaming-silencieux")

    def test_rgb_color_helpers(self) -> None:
        self.assertEqual(read_caelestia_color("primary", self.scheme_file), (0xA1, 0xB2, 0xC3))
        cool = temp_to_rgb(38.0)
        hot = temp_to_rgb(94.0)
        self.assertGreater(cool[2], cool[0])  # blue dominant when cool
        self.assertGreater(hot[0], hot[2])    # red dominant when hot

    def test_ite5570_hidraw_airplane_report_detection(self) -> None:
        self.assertTrue(is_ite5570_airplane_report(bytes([0x04, 0x01])))
        self.assertTrue(is_ite5570_airplane_report(bytes([0x04, 0x00])))  # ASUS TUF F16 FX607VUR firmware quirk
        self.assertFalse(is_ite5570_airplane_report(bytes([0x01, 0x00])))
        self.assertTrue(is_ite5570_airplane_report(bytes([0x5A, 0x88, 0x00])))
        self.assertFalse(is_ite5570_airplane_report(bytes([0x5A, 0x00, 0x00])))

    def test_daemon_socket_rpc_and_software_rgb_cmd0(self) -> None:
        sock_path = self.root / "daemon.sock"
        daemon = ControlCenterDaemon(
            socket_path=sock_path,
            state_path=self.state_file,
            hw=self.hw,
            scheme_path=self.scheme_file,
            socket_group=None,
        )

        async def scenario() -> None:
            await daemon.start()
            try:
                async def rpc(cmd: str, params: dict | None = None) -> dict:
                    reader, writer = await asyncio.open_unix_connection(str(sock_path))
                    writer.write((json.dumps({"cmd": cmd, "params": params or {}}) + "\n").encode())
                    await writer.drain()
                    line = await reader.readline()
                    writer.close()
                    await writer.wait_closed()
                    return json.loads(line.decode())

                # Ping & status
                self.assertTrue((await rpc("ping"))["ok"])
                st = await rpc("get_status")
                self.assertTrue(st["ok"])
                self.assertTrue(st["daemon_connected"])

                # Switch fan profile
                r_fan = await rpc("set_fan_profile", {"profile_id": "performance"})
                self.assertTrue(r_fan["ok"])
                self.assertEqual((self.sysfs / "firmware/acpi/platform_profile").read_text().strip(), "performance")

                # Software RGB caelestia_sync must write cmd=0 with scheme primary color (161, 178, 195)
                r_rgb = await rpc("set_rgb", {"mode": "caelestia_sync"})
                self.assertTrue(r_rgb["ok"])
                await asyncio.sleep(0.08)
                rgb_payload = (self.sysfs / "class/leds/asus::kbd_backlight/kbd_rgb_mode").read_text().strip()
                self.assertTrue(rgb_payload.startswith("0 0 161 178 195 "), f"Unexpected volatile RGB payload: {rgb_payload}")

                # Battery limit & Panel Overdrive
                self.assertEqual((await rpc("set_battery_limit", {"limit": 60}))["battery_limit"], 60)
                self.assertTrue((await rpc("set_panel_overdrive", {"enabled": True}))["panel_overdrive"])

                # Simulate hardware Fn+F5 kernel platform_profile switch (quiet)
                daemon._suppress_watch_until = 0.0
                (self.sysfs / "firmware/acpi/platform_profile").write_text("quiet\n")
                (self.sysfs / "class/hwmon/hwmon8/pwm1_enable").write_text("2\n")
                await asyncio.sleep(0.4)
                st_after = await rpc("get_status")
                self.assertEqual(st_after["state"]["active_profile"], "quiet")
                # Custom curve must be re-applied automatically after kernel Fn+F5 switch
                self.assertEqual((self.sysfs / "class/hwmon/hwmon8/pwm1_enable").read_text().strip(), "1")
            finally:
                await daemon.stop()

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
