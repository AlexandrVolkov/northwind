#!/usr/bin/env python3
"""Tests for G24 (C5): exhaustive binary search for WORK.SPR record 358 (0x0166)."""
from __future__ import annotations

import json
import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import work_358_search_audit as mod  # noqa: E402


class TestWork358Audit(unittest.TestCase):
    def test_fixture_and_doc_offline_consistency(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        # G24 rule: must NOT declare 358 ready or assign unproven dimensions
        self.assertFalse(fixture["verdict"]["consumer_found"])
        self.assertIsNone(fixture["verdict"]["proven_dimensions"])
        self.assertFalse(fixture["verdict"]["ready_for_export"])
        self.assertEqual(fixture["le1_spr_and_raw_blitter_audit"]["total_1e133_callers"], 27)
        self.assertEqual(fixture["le1_spr_and_raw_blitter_audit"]["work_spr_1e133_callers"], 15)
        self.assertEqual(len(fixture["le3_audit"]["widgets_with_frame_358"]), 0)
        self.assertEqual(len(fixture["le3_audit"]["le3_raw_u16_358_outside_ail3dig"]), 0)
        self.assertEqual(len(fixture["wrk_dat_audit"]["wrk_non_opcode_hits"]), 0)
        self.assertEqual(len(fixture["wrk_dat_audit"]["dat_u16_358_hits"]), 0)

    def test_live_regeneration_matches_fixture(self) -> None:
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        fresh = mod.collect(Path(game))
        tracked = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh, tracked)

    def test_sabotage_injected_widget_frame_358_is_detected(self) -> None:
        """Sabotage test: mutating widget 0x410E (357 -> 358) in a copy of LE:3 causes
        scan_le3_widgets_and_items to immediately flag a consumer of record 358."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        exe = (Path(game) / "NORWIND.EXE").read_bytes()
        le3 = bytearray(read_le_objects(exe, INNER_MZ)[1][2]["payload"])

        clean = mod.scan_le3_widgets_and_items(bytes(le3))
        self.assertEqual(clean["widgets_with_frame_358"], [])
        self.assertEqual(clean["le3_raw_u16_358_outside_ail3dig"], [])

        # Widget 0x410E has u16 frame 357 at +0x17 (= 0x4125)
        self.assertEqual(struct.unpack_from("<H", le3, 0x410E + 0x17)[0], 357)
        struct.pack_into("<H", le3, 0x410E + 0x17, 358)

        sabotaged = mod.scan_le3_widgets_and_items(bytes(le3))
        self.assertEqual(len(sabotaged["widgets_with_frame_358"]), 1)
        self.assertEqual(sabotaged["widgets_with_frame_358"][0]["offset"], "0x410E")
        self.assertIn("0x4125", sabotaged["le3_raw_u16_358_outside_ail3dig"])

    def test_sabotage_injected_item_icon_358_is_detected(self) -> None:
        """Sabotage test: writing 358 into item table LE:3 0x4191 entry 4 is immediately caught."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        exe = (Path(game) / "NORWIND.EXE").read_bytes()
        le3 = bytearray(read_le_objects(exe, INNER_MZ)[1][2]["payload"])
        struct.pack_into("<H", le3, 0x4191 + 4 * 0x19, 358)
        sabotaged = mod.scan_le3_widgets_and_items(bytes(le3))
        self.assertEqual(sabotaged["item_table_hits_358"], [4])


if __name__ == "__main__":
    unittest.main()
