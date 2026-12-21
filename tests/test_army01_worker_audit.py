#!/usr/bin/env python3
"""Tests for G29: ARMY__01.WRK worker state tables vs ARMY__02.WRK."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import army01_worker_audit as mod  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class Army01WorkerAuditOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_verify_tables(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)
        self.assertTrue(fixture["summary"]["all_army01_scripts_ported"])
        self.assertTrue(fixture["summary"]["all_army01_fs_handlers_ported"])

        by_key = {(s["wrk"], s["entry"]): s for s in fixture["scripts"]}
        a01_empty = by_key[("ARMY__01.WRK", "0x0A77")]
        a02_empty = by_key[("ARMY__02.WRK", "0x07F5")]
        # States 0..4 identical LE:1 handlers; state 5 empty in ARMY__01 vs 0x877F in ARMY__02
        self.assertEqual(
            [st["le1_target"] for st in a01_empty["states"][:5]],
            [st["le1_target"] for st in a02_empty["states"][:5]],
        )
        self.assertEqual(a01_empty["states"][5]["kind"], "empty_ret")
        self.assertEqual(a02_empty["states"][5]["le1_target"], "0x877F")
        self.assertEqual(a01_empty["init_workflags_0f"], "0x1F")
        self.assertEqual(a02_empty["init_workflags_0f"], "0x3F")
        self.assertFalse(a01_empty["has_ah6_build_table"])
        self.assertTrue(a02_empty["has_ah6_build_table"])

        # G38: verify live Skirmish wiring state and consistency with G33 (wrk-wiring-candidates.json)
        live_wiring = mod.inspect_skirmish_wiring(ROOT)
        self.assertEqual(live_wiring, fixture["skirmish_wiring"])
        self.assertTrue(live_wiring["wood_wired"])
        self.assertFalse(live_wiring["ore_wired"])
        self.assertEqual(live_wiring["overall_status"], "частично")

        g33_path = ROOT / "tests" / "fixtures" / "wrk-wiring-candidates.json"
        if g33_path.is_file():
            g33 = json.loads(g33_path.read_text(encoding="utf-8"))
            self.assertTrue(g33["summary"]["army01_g29_g33_consistent"])
            self.assertEqual(g33["summary"]["army01_wood_wired"], live_wiring["wood_wired"])
            self.assertEqual(g33["summary"]["army01_ore_wired"], live_wiring["ore_wired"])
            self.assertEqual(g33["candidates"][0]["status_2112"], live_wiring["overall_status"])


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "ARMY__01.WRK").is_file(),
    "NORTHWIND_GAME directory with ARMY__01.WRK not set",
)
class Army01WorkerAuditLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_immutable_binary_hashes(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual["source_army01_wrk_sha256"], expected["source_army01_wrk_sha256"])
        self.assertEqual(actual["source_army02_wrk_sha256"], expected["source_army02_wrk_sha256"])
        self.assertEqual(actual["skirmish_wiring"], expected["skirmish_wiring"])
        self.assertEqual(
            [(s["wrk"], s["entry"], s["script_sha256"], [st["le1_target"] for st in s["states"]]) for s in actual["scripts"]],
            [(s["wrk"], s["entry"], s["script_sha256"], [st["le1_target"] for st in s["states"]]) for s in expected["scripts"]],
        )
        self.assertEqual(mod.main(["--game", str(GAME_DIR), "--check"]), 0)

    def test_sabotage_corrupted_state5_entry_detected(self) -> None:
        """Sabotage: overwriting state 5 relative offset in a copy of ARMY__01.WRK 0x0A77 alters decoded state 5."""
        raw = bytearray((GAME_DIR / "ARMY__01.WRK").read_bytes())
        fs_fix = json.loads(mod.FS_FIXTURE.read_text(encoding="utf-8"))
        fs_map = {int(r["fs_offset"], 16): r["target_offset"] for r in fs_fix["service_table"]}
        ann = json.loads(mod.ANNOTATIONS_PATH.read_text(encoding="utf-8"))["regions"]
        before = mod._decode_state_table(bytes(raw), 0x0AE6, 6, fs_map, ann)
        self.assertEqual(before[5]["kind"], "empty_ret")
        # Redirect state 5 to state 4's stub (0x63 -> FS:11D)
        raw[0x0AE6 + 5 * 4 : 0x0AE6 + 6 * 4] = (0x63).to_bytes(4, "little")
        after = mod._decode_state_table(bytes(raw), 0x0AE6, 6, fs_map, ann)
        self.assertEqual(after[5]["kind"], "fs_jmp")
        self.assertNotEqual(before[5], after[5])


if __name__ == "__main__":
    unittest.main()
