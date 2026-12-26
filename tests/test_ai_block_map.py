"""Tests and real input/execution sabotage checks for G134 (AI block pointer map & --ai)."""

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

import ai_block_map_audit as audit  # noqa: E402


class TestAiBlockMap(unittest.TestCase):
    def test_fixture_and_doc_integrity(self):
        fx = json.loads(audit.FIXTURE_PATH.read_text())
        self.assertEqual(fx["ai_block_size"], 0x1A35)
        self.assertGreaterEqual(len(fx["pointer_instructions"]), 19)
        self.assertEqual(len(fx["runs"]), 3)
        for run in fx["runs"]:
            self.assertEqual(len(run["sha1"]), 40)
            self.assertGreater(run["remapped_refs"], 0)
        # war1-300 participant 3 (AI settlement) must have 0 diffs across 250 updates
        war1 = next(r for r in fx["runs"] if r["dump"] == "v16/war1-300.json")
        self.assertNotIn("3", war1["ai_diffs_by_owner"])
        # No hardcoded /tmp paths
        self.assertNotIn("/tmp/", (ROOT / "tools" / "ai_block_map_audit.py").read_text())
        self.assertEqual(audit.DOC_PATH.read_text(), audit.render_doc(fx))

    def test_live_sabotage_remap_and_fog(self):
        game_env = os.environ.get("NORTHWIND_GAME")
        dumps_env = os.environ.get("NORTHWIND_DUMPS")
        if not game_env or not dumps_env:
            self.skipTest("NORTHWIND_GAME or NORTHWIND_DUMPS not set")
        game = Path(game_env)
        war1_path = Path(dumps_env) / "v16/war1-300.json"
        if not (game / "NORWIND.EXE").is_file() or not war1_path.is_file():
            self.skipTest("Game files or war1-300.json not present")

        # 1. Sabotage #1: skip AI block pointer remapping (+9E0 +0F / +1AB +8 / +4F3 +8)
        sab_remap = audit.run_dump_verification(game, war1_path, "v16/war1-300.json", sabotage_skip_remap=True)
        self.assertIn("3", sab_remap["ai_diffs_by_owner"], "Skipping AI pointer remap must break participant 3 squads!")
        p3_first = min(d["update"] for d in sab_remap["remaining_diffs"] if d["owner"] == 3)
        self.assertLessEqual(p3_first, 25, "Unremapped squad target must diverge by u=18")

        # 2. Sabotage #2: remove [18DA] fog mapping
        sab_fog = audit.run_dump_verification(game, war1_path, "v16/war1-300.json", sabotage_no_fog=True)
        self.assertIn("3", sab_fog["ai_diffs_by_owner"], "Removing [18DA] fog must reintroduce 30001 build diff at u=27!")
        self.assertTrue(
            any(d["id"] == "30001" and d["update"] == 27 for d in sab_fog["remaining_diffs"]),
            "Without [18DA] fog, 30001 must diverge at u=27",
        )


if __name__ == "__main__":
    unittest.main()
