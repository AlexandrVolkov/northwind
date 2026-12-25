#!/usr/bin/env python3
"""Tests for G89 tools/make_tribute_surrender_oracle.py (220 Unicorn cases)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import make_tribute_surrender_oracle as mod  # noqa: E402


class TributeSurrenderOracleTests(unittest.TestCase):
    def test_fixture_has_220_boundary_cases(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        self.assertGreaterEqual(data["total_cases"], 200)
        self.assertEqual(data["tribute_count"], 40)
        self.assertEqual(data["surrender_count"], 180)
        # Every surrender case where cb==0 and ai5==0 must transfer index 2 (> thresh) and skip 1 (== thresh) and 3 (leader)
        active = [c for c in data["surrender_cases"] if c["cb"] == 0 and c["ai5"] == 0]
        self.assertGreater(len(active), 50)
        for c in active:
            self.assertIn(2, c["transferred_indices"])
            self.assertNotIn(1, c["transferred_indices"])
            self.assertNotIn(3, c["transferred_indices"])
            self.assertTrue(c["giver_inv_kept"])
            self.assertEqual(c["giver_res_out"], [0, 0, 0, 0])
        blocked = [c for c in data["surrender_cases"] if c["cb"] != 0 or c["ai5"] != 0]
        for c in blocked:
            self.assertEqual(c["transferred_count"], 0)

    def test_report_freshness_and_sabotage(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertEqual(report, mod.render_report(data))
        sabotaged = report.replace("0xC8024", "0x00000", 1)
        self.assertNotEqual(sabotaged, report)


if __name__ == "__main__":
    unittest.main()
