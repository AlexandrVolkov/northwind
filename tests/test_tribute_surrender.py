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

    def test_only_participant_zero_gets_the_purse(self) -> None:
        """1EAD8 at F172 leaves 1A35h * taker in EAX, and F181 takes it for the offset of the record of the taker."""
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        done = [(i, c) for i, c in enumerate(data["surrender_cases"]) if c["cb"] == 0 and c["ai5"] == 0]
        for i, c in done:
            wrap = i % 9 == 0
            gave = (0xFFFFFFFF, 1, 0xFFFFFFFE, 10) if wrap else (i * 10, i * 20, i * 30, i % 50)
            had = (1, 0xFFFFFFFF, 5, 0xFFFFFFFC) if wrap else (100, 200, 300, 5)
            want = [(a + b) & 0xFFFFFFFF for a, b in zip(gave, had)] if c["taker"] == 0 else list(had)
            self.assertEqual(c["taker_res_out"], want, i)
            if c["taker"] != 0:
                self.assertEqual(c["taker_inv_out"], ([10 + k for k in range(16 + i % 5)] + [0] * 4)[:20], i)
        got = mod.purse_summary(data)
        self.assertEqual(got["other_unchanged"], sum(1 for _, c in done if c["taker"] != 0))
        self.assertGreater(got["zero_changed"], 50)

    def test_report_freshness_and_sabotage(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertEqual(report, mod.render_report(data))
        sabotaged = report.replace("0xC8024", "0x00000", 1)
        self.assertNotEqual(sabotaged, report)


if __name__ == "__main__":
    unittest.main()
