#!/usr/bin/env python3
"""Tests for G86 tools/arrival_random_trace.py and tests/fixtures/arrival-random.json."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import arrival_random_trace as mod  # noqa: E402


class ArrivalRandomTests(unittest.TestCase):
    def test_fixture_matches_verified_campaign_time_numbers(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        by_map = {(r["from"], r["map"]): r for r in data["transitions"]}
        self.assertEqual(by_map[(1, 2)]["after_11087_5"], [24, 1])
        self.assertEqual(by_map[(7, 8)]["after_11087_5"], [79, 10])
        self.assertEqual(by_map[(9, 8)]["after_11087_5"], [79, 10])
        self.assertIn((9, 6), by_map)
        self.assertEqual(by_map[(1, 2)]["after_2d9e"], [1, 1])
        self.assertEqual(by_map[(7, 8)]["after_2d9e"], [1, 1])
        self.assertEqual(by_map[(9, 8)]["after_2d9e"], [1, 1])

    def test_report_documents_healstep_proof_and_sabotage(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertEqual(report, mod.render_report(data))
        self.assertIn("11B4E", report)
        self.assertIn("HealStep", report)
        self.assertIn("`24 / 1`", report)
        self.assertIn("`25 / 1`", report)  # the scene of the port on 1→2 comes with a clock that has run 14 steps, the trace with a clock at 0: not the same case (tests/ArrivalWorldChecks.cs compares equal ones)
        sabotaged = report.replace("`24 / 1`", "`26 / 1`", 1)
        self.assertNotEqual(sabotaged, report)


if __name__ == "__main__":
    unittest.main()
