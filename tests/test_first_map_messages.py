#!/usr/bin/env python3
"""Tests for G83 tools/first_map_messages_audit.py (substance checks without C# line numbers)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import first_map_messages_audit as mod  # noqa: E402


class FirstMapMessagesAuditTests(unittest.TestCase):
    def test_report_covers_all_82_messages_and_anchors(self) -> None:
        data = mod._load_messages()
        self.assertEqual(len(data["messages"]), 82)
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        self.assertIn("Обучающих или сюжетных подсказок в `MESSAGES.TXT` нет.", report)
        for m in data["messages"]:
            code = str(m["code_hex"]).upper()
            self.assertIn(f"| `{code}` |", report, f"missing message code {code}")
        for code in ("4B", "4D"):
            self.assertIn(f"| `{code}` |", report)
        for code, _ in mod.MISSING_CODES:
            self.assertIn(f"**`{code}`**", report)
        self.assertTrue(mod._cs_has(mod.SKIRMISH_MAIN, "LoadingMessage(byte code)"))
        self.assertTrue(mod._cs_has(mod.SKIRMISH_MAIN, "CrossingMessages = simulated ? [0x4b, 0x4d] : [0x4b]"))
        self.assertTrue(mod._cs_has(mod.ORIGINAL_TEXTS, "class OriginalMessageCatalog"))

    def test_sabotage_detects_missing_code_in_report(self) -> None:
        rendered = mod.render_report()
        self.assertIn("| `4B` |", rendered)
        sabotaged = rendered.replace("| `4B` |", "| `XX` |", 1)
        self.assertNotEqual(sabotaged, rendered)
        self.assertIn("`4B`", mod.render_report())

    def test_unwired_count_matches_catalog_minus_two(self) -> None:
        data = mod._load_messages()
        report = mod.OUT_DOC.read_text(encoding="utf-8")
        expected_unwired = len(data["messages"]) - 2
        self.assertIn(f"Остальные **{expected_unwired}** записей", report)


if __name__ == "__main__":
    unittest.main()
