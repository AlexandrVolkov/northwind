#!/usr/bin/env python3
"""Tests for G39 player group selection & order Unicorn audit (tools/player_group_selection_audit.py).

Follows G25: verifies semantic/structural invariants, live C# symbol anchors (no line numbers),
order_buttons.json mode targets, Unicorn reproducibility, and sabotage detection.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import docs_link_audit  # noqa: E402
import player_group_selection_audit as mod  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


class PlayerGroupSelectionOfflineTests(unittest.TestCase):
    def test_tracked_fixture_and_doc_invariants(self) -> None:
        self.assertTrue(mod.FIXTURE_PATH.is_file(), "Missing G39 fixture")
        self.assertTrue(mod.DOC_PATH.is_file(), "Missing G39 doc")

        data = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_markdown(data))
        self.assertIn("## Что сделать Claude", doc)

        s = data["summary"]
        self.assertFalse(s["single_click_creates_group"])
        self.assertFalse(s["single_box_creates_group"])
        self.assertEqual(s["multi_box_squad_id"], 0xFF)
        self.assertEqual(s["multi_box_member_count"], 3)
        self.assertTrue(s["multi_box_building_skipped"])
        self.assertEqual(s["move_order_squad_state"], 1)
        self.assertEqual(s["move_order_squad_priority"], 0x80)
        self.assertEqual(s["move_order_target"], [12, 14])
        self.assertEqual(s["move_order_members_receiving_48h"], 3)
        self.assertTrue(s["all_order_modes_match_json"])
        self.assertTrue(s["all_cs_anchors_resolved"])

        # Verify all C# anchors resolve dynamically against live repo
        for anchor in data["cs_anchors"]:
            self.assertTrue(anchor["resolved"], f"Anchor failed: {anchor}")

        # Verify single-unit box cleared unit[+1B] and freed the temporary squad
        s1b = data["scenarios"]["single_unit_box"]["after"]
        self.assertEqual(s1b["g1969_rel"], 64)
        self.assertEqual(s1b["g1c89_is_group"], 0)
        self.assertEqual(s1b["ai_9df_squad_count"], 0)
        self.assertEqual(s1b["ai_7b_allocated_ids"], [])
        self.assertEqual(s1b["units"][0]["squad_1b"], 0)

        # Verify multi-unit box set [1C87]=0xFF, [1C89]=1, [1969]=0, skipped castle
        s2 = data["scenarios"]["multi_unit_box_select"]["after"]
        self.assertEqual(s2["g1969_rel"], 0)
        self.assertEqual(s2["g1c87_squad_id"], 0xFF)
        self.assertEqual(s2["g1c89_is_group"], 1)
        self.assertEqual(s2["ai_9df_squad_count"], 1)
        self.assertEqual(s2["ai_7b_allocated_ids"], [0xFF])
        self.assertEqual([u["squad_1b"] for u in s2["units"]], [0xFF, 0xFF, 0xFF, 0])

        # Verify no broken links or TestRunner modes in generated doc
        self.assertEqual(docs_link_audit.audit_docs(doc_files=[mod.DOC_PATH]), [])


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME not available")
class PlayerGroupSelectionLiveTests(unittest.TestCase):
    def test_unicorn_reproducible_and_check_passes(self) -> None:
        fresh = mod.run_all_scenarios(GAME_DIR, ROOT)
        tracked = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh["summary"], tracked["summary"])
        self.assertEqual(fresh["scenarios"], tracked["scenarios"])
        self.assertEqual(mod.main(["--game", str(GAME_DIR), "--check"]), 0)

    def test_sabotage_corrupted_fixture_and_doc_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad_json = Path(td) / "bad.json"
            bad_doc = Path(td) / "bad.md"
            bad_json.write_text("{}", encoding="utf-8")
            bad_doc.write_text("# tampered\n", encoding="utf-8")
            rc = mod.main(["--game", str(GAME_DIR), "--fixture", str(bad_json), "--doc", str(bad_doc), "--check"])
            self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
