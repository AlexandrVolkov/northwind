#!/usr/bin/env python3
"""Tests for G92 tools/player_clicks_audit.py and tests/fixtures/player-clicks.json."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import player_clicks_audit as mod  # noqa: E402


class PlayerClicksTests(unittest.TestCase):
    def test_fixture_has_all_branches_and_6845_hides_ground_items(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        branches = {r["branch"] for r in data["right_click_4c46"]}
        self.assertTrue({"50F4", "4D50", "53D3", "52A6", "4E40", "4B02"}.issubset(branches))
        vis = {r["label"]: r["al"] for r in data["pointer_6845"]}
        self.assertEqual(vis["предмет на земле (8000h), чужой"], 0)
        self.assertEqual(vis["скрытая чужая яма (+20=0)"], 0)
        self.assertEqual(vis["видимая чужая яма (+20=1)"], 1)
        self.assertEqual(vis["своя яма (+20=0)"], 1)

    def test_report_freshness_and_sabotage(self) -> None:
        data = json.loads(mod.OUT_JSON.read_text(encoding="utf-8"))
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertEqual(report, mod.render_report(data))
        sabotaged = report.replace("`53D3`", "`XXXX`", 1)
        self.assertNotEqual(sabotaged, report)


if __name__ == "__main__":
    unittest.main()
