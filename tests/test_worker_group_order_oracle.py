#!/usr/bin/env python3
"""Tests for G28: Worker group orders (20232 -> 1F62B / 1F71A -> 1ED26 / 1F078)."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import worker_group_order_oracle as mod  # noqa: E402
from forestry_source import source_constants  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class WorkerGroupOrderOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_verify_staggered_dispatch(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)
        self.assertEqual(len(fixture["scenarios"]), 6)
        for s in fixture["scenarios"]:
            self.assertTrue(s["immediate_member_cmds_unchanged"])
            if s["order_kind"] == "mine":
                self.assertEqual(s["squad_after_order"]["state_02"], 10)
                self.assertEqual(len(s["timeline"]), s["n_workers"])
                for m in s["members_final"]:
                    self.assertEqual(m["cmd_14"], "0x61")
                    self.assertEqual(m["target_1c"], s["mine_ref"])
            else:
                self.assertEqual(s["squad_after_order"]["state_02"], 9)
                self.assertEqual(s["squad_after_order"]["step_4b"], 2)
                # Tick 1 broadcasts 0x49 (gather), then 1 worker every 32 ticks gets 0x59 + tree coords
                self.assertEqual(s["timeline"][0]["tick"], 1)
                self.assertTrue(all(c == "0x49" for c in s["timeline"][0]["cmds"]))
                for m in s["members_final"]:
                    self.assertEqual(m["cmd_14"], "0x58")
                    self.assertTrue(12 <= m["tree_32_33"][0] <= 19)
                    self.assertTrue(12 <= m["tree_32_33"][1] <= 19)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class WorkerGroupOrderLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_empty_mine_disbands_squad_instead_of_dispatching_60h(self) -> None:
        """Sabotage: setting mine ore (+0x24) = 0 must cause 1F653 to disband the squad instead of issuing 0x61."""
        raw = (GAME_DIR / "NORWIND.EXE").read_bytes()
        le3 = mod._load_relocated_le3(raw)
        dat2 = (GAME_DIR / "ARMY__02.DAT").read_bytes()
        rng = bytes(source_constants(GAME_DIR)["random_values"])
        res = mod.run_scenario(GAME_DIR, le3, dat2, rng, order_kind="mine", n_workers=4, mine_ore=0, ticks=64)
        self.assertEqual(res["timeline"], [])
        self.assertTrue(all(m["cmd_14"] == "0x01" for m in res["members_final"]))
        self.assertTrue(all(m["squad_1b"] == 0 for m in res["members_final"]))


if __name__ == "__main__":
    unittest.main()
