#!/usr/bin/env python3
"""Tests for G93 tools/object_turns_audit.py including source-removal sabotage."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import object_turns_audit as mod  # noqa: E402


@unittest.skipUnless(mod.GAME.exists() and mod.DISASM.exists(), "needs NORTHWIND_GAME and NORTHWIND_DISASM (branch game-files)")
class ObjectTurnsTests(unittest.TestCase):
    def test_report_covers_all_79_templates_and_matches(self) -> None:
        rows = mod.audit()
        self.assertEqual(len(rows), 79)
        self.assertEqual(mod.OUT_DOC.read_text(encoding="utf-8"), mod.render_report())

    def test_sabotage_removing_manuscript_ah1_call_flags_missing(self) -> None:
        rel = "scripts/SkirmishGroundItems.cs"
        orig = (ROOT / rel).read_text(encoding="utf-8")
        needle = "OriginalObjectScripts.Manuscript(_groundItemWorld, page.Record, 1"
        self.assertIn(needle, orig)
        sabotaged_src = orig.replace(needle, "// removed")
        rows = mod.audit(sources={rel: sabotaged_src})
        manuscripts = [r for r in rows if r["tf"] == "ARMY__03.DAT" and r["ti"] in (24, 25, 26)]
        self.assertEqual(len(manuscripts), 3)
        for m in manuscripts:
            self.assertEqual(m["status"], "ХОДА НЕТ")


if __name__ == "__main__":
    unittest.main()
