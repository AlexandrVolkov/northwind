"""G142 tests: mission/campaign outcome paths ([1EC6], 11D2E, 3221..3302, region readers)
with live Unicorn re-execution and real x86/WRK instruction sabotage."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import mission_outcomes_audit as audit  # noqa: E402


class MissionOutcomesTests(unittest.TestCase):
    def test_live_check_and_fixture_invariants(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)
        data = json.loads(audit.OUT_FIXTURE.read_text(encoding="utf-8"))
        total_cases = (
            len(data["writer_cases"])
            + len(data["dispatch_cases"])
            + len(data["region_growth_cases"])
        )
        self.assertGreaterEqual(total_cases, 20)
        self.assertEqual(len(data["binary"]["writes_1ec6"]), 16)
        self.assertEqual(len(data["binary"]["wrk_1a3_callers"]), 1)
        self.assertEqual(data["binary"]["wrk_1a3_callers"][0]["file"], "ARMY__00.WRK")
        self.assertEqual(data["binary"]["wrk_1a3_callers"][0]["offset"], "0x3E9")

        # Dead code proof for 10BD4, 10ECE, 110C8
        for proc in ("10BD4", "10ECE", "110C8"):
            info = data["binary"]["call_audit"][proc]
            self.assertEqual(info["direct_calls"], [])
            self.assertEqual(info["raw_dwords"], [])
            self.assertEqual(info["prev_byte"], "0xC3")

        # Region growth comparison proof
        by_mode = {r["mode"]: r for r in data["region_growth_cases"]}
        no_bd4 = by_mode["without_10bd4_original_exe"]
        with_bd4 = by_mode["with_10bd4_current_port"]
        self.assertFalse(no_bd4["revisit_10fde_called"])
        self.assertEqual(no_bd4["revisit_10fde_loss"], 0)
        self.assertTrue(with_bd4["revisit_10fde_called"])
        self.assertGreater(with_bd4["revisit_10fde_loss"], 0)
        self.assertEqual(no_bd4["magus_11cc9_free_regions"], with_bd4["magus_11cc9_free_regions"])
        self.assertEqual(no_bd4["campaign_map_1a14e_green"], with_bd4["campaign_map_1a14e_green"])

    def test_real_x86_and_wrk_sabotage(self) -> None:
        gdir = audit.game_dir_from_env()
        if gdir is None:
            self.skipTest("NORTHWIND_GAME not set")

        # Sabotage 1: patch LE1:0x3257 (cmp byte ptr [1EC6], 3 -> 9) in frame dispatch
        bad_disp = audit.run_frame_dispatch_cases(gdir, le1_patches=[(0x3257, b"\x09")])
        d03 = next(c for c in bad_disp if c["id"] == "D_03_campaign_victory")
        self.assertEqual(d03["end"], "0x319F")
        self.assertEqual(d03["fa79_key"], [])

        # Sabotage 2: patch ARMY__00.WRK:0x3E8 (mov al, 3 -> mov al, 2) on map 10 exit
        bad_wrk = audit.run_writer_cases(gdir, wrk_patches=[(0x3E8, b"\x02")])
        w11a = next(c for c in bad_wrk if c["id"] == "W11a_11D2E_map10_exit_win")
        self.assertEqual(w11a["after_1ec6"], 2)

        # Sabotage 3: patch LE1:0x4542 (mov byte ptr [1EC6], 2 -> 0) in 44C0 defeat
        bad_defeat = audit.run_writer_cases(gdir, le1_patches=[(0x4542, b"\x00")])
        w02b = next(c for c in bad_defeat if c["id"] == "W02b_453C_defeat_19ea0")
        self.assertEqual(w02b["after_1ec6"], 0)


if __name__ == "__main__":
    unittest.main()
