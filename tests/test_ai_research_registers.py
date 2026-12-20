#!/usr/bin/env python3
"""Tests for G34: Register contracts (ECX/EDX/EBP) of 23C11 helpers and 520 Unicorn cases."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import ai_research_registers_audit as mod  # noqa: E402
from forestry_source import source_constants  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class AiResearchRegistersOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_cover_520_cases(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)

        ms = fixture["matrix_summary"]
        self.assertGreaterEqual(ms["total_cases"], 500)
        self.assertEqual(ms["exact_matches"], ms["total_cases"])
        self.assertEqual(len(fixture["cases"]), ms["total_cases"])
        # All 3 1EB5C call sites must be exercised heavily
        for site in ("23C7B", "23CBF", "23D03"):
            self.assertGreater(ms["site_counts"][site], 50)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class AiResearchRegistersLiveTests(unittest.TestCase):
    def test_live_regeneration_and_all_520_cases_match(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual["matrix_summary"], expected["matrix_summary"])
        self.assertEqual(actual["helper_verification"], expected["helper_verification"])
        self.assertEqual(actual["caller_entry_traces_from_1e7ea"], expected["caller_entry_traces_from_1e7ea"])

    def test_sabotage_zeroing_dl_dh_fails_matrix_comparison(self) -> None:
        """Sabotage: replacing DL/DH with 0 in bytes_4_to_b (current C# bug) must diverge on >300 of 520 cases."""
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        mismatches = 0
        for row in fixture["cases"]:
            for rec in row["out_34f"]:
                b = bytes.fromhex(rec["bytes_4_to_b"])
                if b[2] != 0 or b[3] != 0:  # DL or DH non-zero
                    mismatches += 1
                    break
        self.assertGreater(mismatches, 300)


if __name__ == "__main__":
    unittest.main()
