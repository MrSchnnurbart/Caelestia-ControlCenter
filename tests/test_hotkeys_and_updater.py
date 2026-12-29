"""Unit tests for FN hotkeys (Hyprland Lua generation, device parsing) and Git auto-updater."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from caelestia_cc.cli import build_parser
from caelestia_cc.hotkeys import (
    detect_touchpad_devices,
    detect_touchpad_name,
    read_rfkill_soft_states,
    render_hyprland_binds_lua,
)
from caelestia_cc.updater import apply_update, check_update


class TestHotkeysAndUpdater(unittest.TestCase):
    def test_cli_parser_and_help(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["battery", "80"])
        self.assertEqual(args.command, "battery")
        self.assertEqual(args.limit, 80)
        self.assertIn("battery", parser.format_help())

    def test_detect_touchpad_from_hyprctl_json(self) -> None:
        sample = json.dumps({
            "mice": [
                {"name": "logitech-g-pro"},
                {"name": "asup1205:00-093a:2008-mouse"},
                {"name": "asup1205:00-093a:2008-touchpad"},
            ]
        })
        self.assertEqual(detect_touchpad_name(sample), "asup1205:00-093a:2008-touchpad")
        self.assertEqual(
            detect_touchpad_devices(sample),
            ["asup1205:00-093a:2008-touchpad", "asup1205:00-093a:2008-mouse"],
        )

    def test_rfkill_soft_states_locale_independent(self) -> None:
        from unittest.mock import patch
        from caelestia_cc.hotkeys import toggle_airplane_mode

        with tempfile.TemporaryDirectory() as tmp:
            rf = Path(tmp)
            (rf / "rfkill0").mkdir()
            (rf / "rfkill1").mkdir()
            (rf / "rfkill0/type").write_text("bluetooth\n")
            (rf / "rfkill1/type").write_text("wlan\n")
            (rf / "rfkill0/soft").write_text("1\n")
            (rf / "rfkill1/soft").write_text("0\n")
            self.assertEqual(read_rfkill_soft_states(rf), [True, False])

            lock = rf / "airplane.lock"
            calls: list[list[str]] = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                if "block" in cmd:
                    (rf / "rfkill0/soft").write_text("1\n")
                    (rf / "rfkill1/soft").write_text("1\n")
                elif "unblock" in cmd:
                    (rf / "rfkill0/soft").write_text("0\n")
                    (rf / "rfkill1/soft").write_text("0\n")

            with patch("caelestia_cc.hotkeys.subprocess.run", side_effect=fake_run), \
                 patch("caelestia_cc.hotkeys.subprocess.Popen"), \
                 patch("caelestia_cc.hotkeys.send_toast"):
                # 1st press: wlan is unblocked -> blocks all
                r1 = toggle_airplane_mode(rfkill_sysfs=rf, lock_file=lock, debounce_seconds=0.5)
                self.assertEqual(r1, {"ok": True, "airplane": True})
                # Immediate duplicate event (dual WMI+ITE) -> debounced!
                r_dup = toggle_airplane_mode(rfkill_sysfs=rf, lock_file=lock, debounce_seconds=0.5)
                self.assertTrue(r_dup.get("debounced"))
                # 2nd press after debounce -> unblocks all
                r2 = toggle_airplane_mode(rfkill_sysfs=rf, lock_file=lock, debounce_seconds=0.0)
                self.assertEqual(r2, {"ok": True, "airplane": False})
                self.assertEqual(read_rfkill_soft_states(rf), [False, False])

    def test_render_hyprland_binds_lua(self) -> None:
        import ctypes
        from caelestia_cc.constants import DEFAULT_HOTKEYS

        lua = render_hyprland_binds_lua()
        # ASUS TUF F16 exact WMI keymap: Armoury Crate = XF86Launch3, Aura (Fn+F4) = XF86Launch4, Fan (Fn+F5) = XF86Fn_F5
        self.assertIn('hl.bind("XF86Launch3", hl.dsp.exec_cmd("caelestia-cc hotkey armoury")', lua)
        self.assertIn('hl.bind("XF86Launch4", hl.dsp.exec_cmd("caelestia-cc hotkey aura")', lua)
        self.assertIn('hl.bind("XF86Fn_F5", hl.dsp.exec_cmd("caelestia-cc hotkey fan")', lua)
        self.assertIn('hl.bind("XF86TouchpadToggle", hl.dsp.exec_cmd("caelestia-cc hotkey touchpad")', lua)
        self.assertIn('hl.bind("XF86RFKill", hl.dsp.exec_cmd("caelestia-cc hotkey airplane")', lua)
        self.assertIn('hl.bind("code:255", hl.dsp.exec_cmd("caelestia-cc hotkey airplane")', lua)
        self.assertIn('hl.bind("XF86WLAN", hl.dsp.exec_cmd("caelestia-cc hotkey airplane")', lua)

        # Verify every default hotkey uses a valid XKB keysym or Hyprland code:<N>
        try:
            xkb = ctypes.CDLL("libxkbcommon.so.0")
            xkb.xkb_keysym_from_name.argtypes = [ctypes.c_char_p, ctypes.c_int]
            xkb.xkb_keysym_from_name.restype = ctypes.c_uint32
            for entry in DEFAULT_HOTKEYS:
                for key in entry["keys"]:
                    if key.startswith("code:"):
                        self.assertTrue(key[5:].isdigit())
                        continue
                    sym = xkb.xkb_keysym_from_name(key.encode("utf-8"), 0)
                    self.assertNotEqual(sym, 0, f"Invalid XKB keysym in DEFAULT_HOTKEYS: {key}")
        except OSError:
            pass

    def test_git_check_and_apply_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bare = root / "remote.git"
            work_up = root / "upstream"
            local = root / "local"

            def git(cwd: Path, *args: str) -> None:
                subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)

            bare.mkdir()
            git(bare, "init", "--bare", "-b", "main")

            subprocess.run(["git", "clone", str(bare), str(work_up)], check=True, capture_output=True)
            git(work_up, "config", "user.name", "Tester")
            git(work_up, "config", "user.email", "tester@example.com")
            (work_up / "VERSION").write_text("1.0.0\n")
            git(work_up, "add", "VERSION")
            git(work_up, "commit", "-m", "Initial v1.0.0")
            git(work_up, "push", "-u", "origin", "main")

            subprocess.run(["git", "clone", str(bare), str(local)], check=True, capture_output=True)
            git(local, "config", "user.name", "Tester")
            git(local, "config", "user.email", "tester@example.com")

            # Initially up to date
            chk0 = check_update(local)
            self.assertTrue(chk0["ok"])
            self.assertFalse(chk0["update_available"])

            # Push a new commit upstream
            (work_up / "VERSION").write_text("1.1.0\n")
            git(work_up, "add", "VERSION")
            git(work_up, "commit", "-m", "feat: release v1.1.0")
            git(work_up, "push", "origin", "main")

            # Check detects update + changelog
            chk1 = check_update(local)
            self.assertTrue(chk1["ok"])
            self.assertTrue(chk1["update_available"])
            self.assertEqual(chk1["behind"], 1)
            self.assertEqual(chk1["remote_version"], "1.1.0")
            self.assertEqual(chk1["changelog"][0]["subject"], "feat: release v1.1.0")

            # Apply update pulls fast-forward cleanly
            res = apply_update(local)
            self.assertTrue(res["ok"])
            self.assertTrue(res["updated"])
            self.assertEqual(res["version"], "1.1.0")
            self.assertEqual((local / "VERSION").read_text().strip(), "1.1.0")


if __name__ == "__main__":
    unittest.main()
