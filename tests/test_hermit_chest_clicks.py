"""Tests and real x86/data sabotage checks for G137 (hermit chest/jug war warning)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import hermit_chest_click_audit as audit  # noqa: E402


class TestHermitChestClicks(unittest.TestCase):
    def test_fixture_and_doc(self):
        fx = json.loads(audit.FIXTURE_PATH.read_text())
        self.assertGreaterEqual(fx["total_clicks"], 40)
        self.assertEqual(fx["total_scenarios"], 120)
        self.assertEqual(fx["total_clicks"], 240)
        self.assertEqual(len(fx["scenario_containers"]), 31)
        # Every single container on all 12 maps must warn on click 1 and declare war on click 2
        for it in fx["scenario_containers"]:
            self.assertFalse(it["is_last_slot"])
            self.assertEqual(it["class_0d"], "0x06")
            self.assertTrue(it["click1"].startswith("EDD5(0x93)"))
            self.assertTrue(it["click2"].startswith("EDD5(0x05,"))
        # No hardcoded /tmp paths
        self.assertNotIn("/tmp/", (ROOT / "tools" / "hermit_chest_click_audit.py").read_text())
        self.assertEqual(audit.DOC_PATH.read_text(), audit.render_doc(fx))

    def test_live_x86_and_input_sabotage(self):
        game_env = os.environ.get("NORTHWIND_GAME")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not available")
        images = audit.load_base_images(Path(game_env))

        # Baseline: peaceful owner 6 ARMY__03:9 warns on click 1 and declares war on click 2
        clean = audit.run_click_case(images, 9, 6, 7, False, "right_click", "single_unit")
        self.assertEqual(clean["clicks"][0]["edd5"], [[147, 0, 0]])
        self.assertFalse(clean["clicks"][0]["order_issued"])
        self.assertEqual(clean["clicks"][1]["edd5"], [[5, 6, 0]])
        self.assertTrue(clean["clicks"][1]["order_issued"])
        self.assertEqual(clean["clicks"][1]["hostile_player"], "0x40")

        # Sabotage #1 (x86 instruction byte): patch LE1:4F00 cmp al, 2 -> cmp al, 9
        sab_x86 = audit.run_click_case(images, 9, 6, 7, False, "right_click", "single_unit", patch_4f00_imm=9)
        self.assertEqual(sab_x86["clicks"][0]["edd5"], [], "Patched 4F00 must skip 0x93 warning")
        self.assertTrue(sab_x86["clicks"][0]["order_issued"], "Patched 4F00 must attack immediately on click 1")
        self.assertEqual(sab_x86["clicks"][0]["hostile_player"], "0x0")

        # Sabotage #2 (DAT[40] input mutation): set bit 0x8000 on ARMY__03:9 -> 6845 rejects object
        sab_dat = audit.run_click_case(images, 9, 6, 7, False, "right_click", "single_unit", patch_dat40_or=0x8000)
        self.assertEqual(sab_dat["clicks"][0]["class_0d"], "0x00")
        self.assertEqual(sab_dat["clicks"][0]["edd5"], [])
        self.assertFalse(sab_dat["clicks"][0]["order_issued"])


if __name__ == "__main__":
    unittest.main()
