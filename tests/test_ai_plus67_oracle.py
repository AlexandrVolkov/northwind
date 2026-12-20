#!/usr/bin/env python3
"""Tests for G26: Unpatched Unicorn oracle for AI +34F bytes +6/+7 divergence."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_ai_plus67_oracle as mod  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class AiPlus67OracleOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_substantive(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)
        self.assertTrue(fixture["layout"]["unpatched_le1"])
        self.assertEqual(fixture["layout"]["stubbed_callees"], [])
        self.assertEqual(len(fixture["scenarios"]), 4)

        by_id = {s["id"]: s for s in fixture["scenarios"]}
        # Linear scenarios must flip build decision vs current C#
        for sid in ("child_index_5_linear_tmpl7", "direct_mode1_linear_tmpl7"):
            s = by_id[sid]
            self.assertTrue(s["order_completed"])
            self.assertFalse(s["csharp_current_comparison"]["csharp_order_completed"])
            self.assertTrue(s["csharp_current_comparison"]["decision_flipped"])
        # Non-linear scenarios must diverge in builder +2D/+2F coords vs current C#
        for sid in ("child_index_5_nonlinear_tmpl3", "direct_mode1_nonlinear_tmpl3"):
            s = by_id[sid]
            self.assertTrue(s["order_completed"])
            self.assertTrue(s["csharp_current_comparison"]["builder_coords_differ"])


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class AiPlus67OracleLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_zeroing_plus6_flips_linear_decision_and_shifts_coords(self) -> None:
        """Sabotage: zeroing +6/+7 after turn 1 must break linear build and alter non-linear x1/y1."""
        spec_lin = mod.SCENARIO_SPECS[0]
        native_lin = mod.run_scenario(GAME_DIR, spec_lin)
        sabotaged_lin = mod.run_scenario(GAME_DIR, spec_lin, zero_34f_after_turn1=[6, 7])
        self.assertTrue(native_lin["order_completed"])
        self.assertFalse(sabotaged_lin["order_completed"])
        self.assertEqual(native_lin["orders_issued"][2]["cmd"], 0x59)
        self.assertEqual(sabotaged_lin["orders_issued"][2]["cmd"], 0x01)

        spec_nl = mod.SCENARIO_SPECS[3]
        native_nl = mod.run_scenario(GAME_DIR, spec_nl)
        sabotaged_nl = mod.run_scenario(GAME_DIR, spec_nl, zero_34f_after_turn1=[6, 7])
        self.assertEqual(native_nl["orders_issued"][1]["coords_29_2f"], [480, 320, 256, 64])
        self.assertEqual(sabotaged_nl["orders_issued"][1]["coords_29_2f"], [480, 320, 0, 0])


if __name__ == "__main__":
    unittest.main()
