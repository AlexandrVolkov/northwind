"""Tests for G18 (C99) indirect mission-condition paths in LE:1 and WRK."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import mission_indirect_paths_audit as audit  # noqa: E402
from analyze_executable import analyze  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class MissionIndirectPathsOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = audit.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, audit.render_markdown(fixture))

    def test_expected_paths_and_invariants(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        scan = fixture["wrk_mission_fs_scan"]
        self.assertEqual(scan["ARMY__00.WRK"]["FS:0x1A3 (0x11D2E)"], ["0x03E9"])
        self.assertEqual(scan["ARMY__02.WRK"]["FS:0x197 (0x12588)"], ["0x01B2"])
        self.assertEqual(len(scan["ARMY__03.WRK"]["FS:0x18F (0x103EC)"]), 6)
        self.assertEqual(len(scan["ARMY__03.WRK"]["FS:0x18B (0x11CC9)"]), 2)
        self.assertEqual(len(scan["ARMY__03.WRK"]["FS:0x197 (0x12588)"]), 9)

        v = fixture["verifications"]
        self.assertEqual(v["A_rockfall_exit_victory"]["victory_count"], 4)
        self.assertFalse(v["B_castle_destruction_drop"]["castle_ever_set_1ec6"])
        self.assertFalse(v["B_castle_destruction_drop"]["alive_leader_ever_lost"])
        self.assertGreater(v["B_castle_destruction_drop"]["total_a758_drop_calls"], 0)
        self.assertEqual(v["C_hermit_region_thresholds"]["counts_observed"], list(range(10)))

        d_cases = {c["case"]: c for c in v["D_beacon_transfer_103ec"]["cases"]}
        self.assertEqual(d_cases["oob_region"]["al"], 0xFF)
        self.assertEqual(d_cases["non_leader_unit"]["state_1ec6"], 0)
        self.assertEqual(d_cases["player_leader_transfer"]["state_1ec6"], 1)
        self.assertEqual(d_cases["player_leader_transfer"]["resources_after"], [200, 100, 50])
        self.assertTrue(d_cases["player_leader_transfer"]["inventory_cleared"])

        e = v["E_le1_state_writers"]
        self.assertEqual([r["state_1ec6"] for r in e["f3_reload_10032"]], [5, 0])
        self.assertEqual([r["state_1ec6"] for r in e["menu_exit_11305"]], [0xFF, 0])
        self.assertEqual([r["state_1ec6"] for r in e["demo_abort_115f4"]], [0, 0xFF, 0xFF])


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class MissionIndirectPathsLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = audit.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_breaking_fs1a3_eliminates_rockfall_victories(self) -> None:
        """Redirecting FS:0x1A3 from 0x11D2E to a plain RET (0xE65A) must drop victories 4 -> 0."""
        raw, le, objs = load_verified_exe(GAME_DIR)
        report, _ = analyze(GAME_DIR)
        sabotaged = [
            ({**item, "target_offset": 0xE65A} if item["fs_slot"] == 0x1A3 else item)
            for item in report["fs_assignments"]
        ]
        res = audit.verify_rockfall_exit(GAME_DIR, sabotaged, objs[1]["payload"], objs[2]["payload"])
        self.assertEqual(res["victory_count"], 0)


if __name__ == "__main__":
    unittest.main()
