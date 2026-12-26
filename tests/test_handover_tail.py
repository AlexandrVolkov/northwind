#!/usr/bin/env python3
"""Tests for G87 tools/make_handover_tail_oracle.py and fixture."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import make_handover_tail_oracle as mod  # noqa: E402


class HandoverTailOracleTests(unittest.TestCase):
    def test_all_six_cases_remove_at_tick_6_and_bump_19f5(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(len(data["cases"]), 6)
        for c in data["cases"]:
            self.assertEqual(c["removed_events"][0]["tick"], 6)
            self.assertEqual(c["effect_calls"][0]["tick"], 1)
            self.assertEqual(c["ticks"][0]["old"]["planes"], 0)
            self.assertGreater(c["ticks"][0]["new"]["planes"], 0)
            self.assertEqual(c["ticks"][1]["attacker_target1c"], "0")
            self.assertEqual(c["ticks"][6]["old_part"]["lost_units_19f5"], 1)
            self.assertEqual(c["ticks"][6]["old_part"]["lost_bld_19f9"], 0)
            self.assertFalse(c["ticks"][6]["old_in_chain"])

    def test_report_matches_fixture_and_sabotage(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertEqual(report, mod.render_report(data))
        sabotaged = report.replace("1 (тик 1)", "0", 1)
        self.assertNotEqual(sabotaged, report)


if __name__ == "__main__":
    unittest.main()
