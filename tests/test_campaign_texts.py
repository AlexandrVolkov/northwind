"""G64 tests: campaign texts audit freshness, counts, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_texts_audit as audit  # noqa: E402


class CampaignTextsAuditTest(unittest.TestCase):
    def test_report_matches_tool_output(self) -> None:
        self.assertTrue(audit.OUT_DOC.exists())
        self.assertEqual(audit.OUT_DOC.read_text(encoding="utf-8"), audit.render_report())

    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_strings_counts_match_index(self) -> None:
        rows = audit._load_strings()
        self.assertEqual(len(rows), 518)
        self.assertEqual(audit._count_range(rows, "LE:3", 0x1A56, 0x3B27), 176)
        self.assertEqual(audit._count_range(rows, "LE:3", 0x4515, 0x4670), 24)
        self.assertEqual(audit._count_range(rows, "LE:3", 0xC953, 0xC9C4), 10)
        self.assertEqual(len(audit._per_map_rows()), 12)

    def test_sabotage_detects_missing_diplomacy_and_tampered_strings(self) -> None:
        rows = audit._load_strings()
        tampered_rows = [r for r in rows if not (r["source"] == "LE:3" and r["offset"] == 0x4515)]
        with mock.patch.object(audit, "_load_strings", return_value=tampered_rows):
            tampered_doc = audit.render_report()
        self.assertNotEqual(tampered_doc, audit.OUT_DOC.read_text(encoding="utf-8"))

        flags = audit._port_wiring_flags()
        flags["diplomacy_ui_wired"] = True
        with mock.patch.object(audit, "_port_wiring_flags", return_value=flags):
            updated_doc = audit.render_report()
        self.assertNotEqual(updated_doc, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
