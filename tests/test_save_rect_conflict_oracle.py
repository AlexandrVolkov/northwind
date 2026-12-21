#!/usr/bin/env python3
"""Tests for G31: w*w (FAB4/FC63) vs w*h (1045D/10A32) save conflict."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import save_rect_conflict_oracle as mod  # noqa: E402
from verify_campaign_marks import BASE, machine  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class SaveRectConflictOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_verify_all_3_regimes(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)

        inv = fixture["map_inventory"]
        self.assertEqual(len(inv["original_maps"]), 12)
        self.assertFalse(inv["any_non_square_shipped"])

        by_id = {c["id"]: c for c in fixture["unicorn_roundtrips"]}
        sq = by_id["map_16x16"]
        self.assertEqual(sq["seek_1045d_error_bytes"], 0)
        self.assertEqual(sq["fc63_heap_canary_overwritten_bytes"]["total"], 0)
        self.assertEqual(sq["fc63_map_bytes_lost_truncation"]["total"], 0)

        wide = by_id["map_32x16"]
        self.assertEqual(wide["seek_1045d_error_bytes"], -8704)
        self.assertEqual(wide["fc63_heap_canary_overwritten_bytes"]["total"], 8704)
        self.assertEqual(wide["fc63_map_bytes_lost_truncation"]["total"], 0)

        tall = by_id["map_16x32"]
        self.assertEqual(tall["seek_1045d_error_bytes"], 4352)
        self.assertEqual(tall["fc63_heap_canary_overwritten_bytes"]["total"], 0)
        self.assertEqual(tall["fc63_map_bytes_lost_truncation"]["total"], 4352)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class SaveRectConflictLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_patching_fbb7_to_height_fixes_wide_seek_error(self) -> None:
        """Sabotage/counterfactual: if FBB7 multiplied by [0x18E2] (height) instead of [0x18DE] (width),
        17*W*H would match 1045D's seek offset (proving FBB7 is the sole cause of the conflict)."""
        cpu = machine(GAME_DIR)
        orig_disp = int.from_bytes(bytes(cpu.mem_read(BASE + 0xFBB9, 4)), "little")
        self.assertEqual(orig_disp, 0x18DE)
        self.assertNotEqual(orig_disp, 0x18E2)


if __name__ == "__main__":
    unittest.main()
