#!/usr/bin/env python3
"""Tests for G23 (C95): AI 3-byte divergence audit (+353h, +354h, +359h) and +355h/+356h behavior."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import ai_divergence_audit as mod  # noqa: E402


class TestAiDivergenceAudit(unittest.TestCase):
    def test_fixture_and_doc_offline_consistency(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertTrue(fixture["summary"]["three_reported_bytes_dead_on_all_gameplay_paths"])
        self.assertTrue(fixture["summary"]["adjacent_dl_dh_bytes_can_alter_ai_decisions"])
        self.assertEqual(fixture["summary"]["total_scenarios"], 5)
        self.assertEqual(fixture["summary"]["scenarios_with_behavioral_divergence"], 3)

        # Verify exact 3 bytes from ai-oracle.md
        base = fixture["baseline_turn1_leftover_origin"]["diverging_bytes"]
        self.assertEqual(base["0x353_rec+4_cl"]["exe"], 0xFF)
        self.assertEqual(base["0x354_rec+5_ch"]["exe"], 0x0A)
        self.assertEqual(base["0x359_rec+A_ebp_hi_lo"]["exe"], 0x04)

    def test_live_regeneration_matches_fixture(self) -> None:
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        fresh = mod.collect(Path(game))
        tracked = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh, tracked)

    def test_sabotage_zeroing_dl_at_1eb13_eliminates_decision_flip(self) -> None:
        """Sabotage test: patching 1EB13 (mov [edi+6], dl -> nop;nop;nop) changes EXE Scenario 4
        from building (cmd=0x59, completed=True) to refusing (cmd=0x01, completed=False)."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        game_path = Path(game)
        normal = mod.run_mode5_lifecycle(
            game_path, tmpl=7, producer_tmpl=15, child_index=5, nearby_building=True,
            gold=300, wood=300, ore=600,
        )
        sabotaged = mod.run_mode5_lifecycle(
            game_path, tmpl=7, producer_tmpl=15, child_index=5, nearby_building=True,
            gold=300, wood=300, ore=600,
            patch_le1={0x1EB13: b"\x90\x90\x90"},  # NOP out mov [edi+6], dl
        )
        self.assertTrue(normal["order_completed"])
        self.assertEqual(normal["objects"][2]["cmd"], "0x59")
        self.assertFalse(sabotaged["order_completed"])
        self.assertEqual(sabotaged["objects"][2]["cmd"], "0x01")

    def test_sabotage_corrupting_convert_22a33_exposes_dead_cl_if_not_overwritten(self) -> None:
        """Sabotage test: NOPing 22A33 (mov [edi+4], cl) inside Convert 22A2B causes the dead
        byte +4 (0xFF vs 0x00) to leak into Mode 3 and diverge builder X coordinates."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        game_path = Path(game)
        # With 22A33 intact, +4=0xFF vs +4=0x00 produce identical builder coords
        ok_exe = mod.run_mode5_lifecycle(
            game_path, tmpl=3, producer_tmpl=10, child_index=0, nearby_building=True,
            gold=500, wood=500, ore=1000,
        )
        ok_cs = mod.run_mode5_lifecycle(
            game_path, tmpl=3, producer_tmpl=10, child_index=0, nearby_building=True,
            gold=500, wood=500, ore=1000, override_bytes={4: 0, 5: 0, 10: 0},
        )
        self.assertEqual(ok_exe["objects"][1]["coords_29_2f"], ok_cs["objects"][1]["coords_29_2f"])

        # With 22A33 NOPed, +4=0xFF leaks directly into builder +29h!
        sab_exe = mod.run_mode5_lifecycle(
            game_path, tmpl=3, producer_tmpl=10, child_index=0, nearby_building=True,
            gold=500, wood=500, ore=1000, patch_le1={0x22A33: b"\x90\x90\x90"},
        )
        sab_cs = mod.run_mode5_lifecycle(
            game_path, tmpl=3, producer_tmpl=10, child_index=0, nearby_building=True,
            gold=500, wood=500, ore=1000, override_bytes={4: 0, 5: 0, 10: 0},
            patch_le1={0x22A33: b"\x90\x90\x90"},
        )
        self.assertNotEqual(sab_exe["objects"][1]["coords_29_2f"], sab_cs["objects"][1]["coords_29_2f"])


if __name__ == "__main__":
    unittest.main()
