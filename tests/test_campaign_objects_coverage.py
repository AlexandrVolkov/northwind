"""G81 tests: story objects coverage freshness, completeness, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_objects_coverage as cov  # noqa: E402


class CampaignObjectsCoverageTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(cov.main(["--check"]), 0)

    def test_all_templates_have_handlers(self) -> None:
        rows = cov.scan_templates()
        self.assertGreaterEqual(len(rows), 35)
        unhandled = [r for r in rows if r["handler"] == "НЕТ"]
        self.assertEqual(unhandled, [])

    def test_sabotage_detects_unhandled_template(self) -> None:
        rows = cov.scan_templates()
        fake = [*rows, {"tf": "ARMY__03.DAT", "ti": 99, "name": "TestObj", "maps": [1], "count": 1, "handler": "НЕТ", "check": "НЕТ", "sees": "—", "skirmish_checked": False}]
        doc = cov.render_report(fake)
        self.assertIn("НЕТ ОБРАБОТЧИКА", doc)
        self.assertNotEqual(doc, cov.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
