"""G74 tests: hardcoded slot comparison audit freshness and sabotage detection."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import hardcoded_slots_audit as audit  # noqa: E402


class HardcodedSlotsAuditTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_finds_expected_high_priority_sites(self) -> None:
        found = {f["id"]: f for f in audit.scan_findings()}
        self.assertIn("S01", found)
        self.assertIn("S02", found)
        self.assertIn("S03", found)
        self.assertIn("S04", found)
        self.assertEqual(len(found), 12)

    def test_sabotage_detects_fixed_site_change(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td)
            p = fake_root / "scripts" / "SkirmishCampaign.cs"
            p.parent.mkdir(parents=True)
            p.write_text("for (int slot = 0; slot < _participantCount; slot++) {}\n", encoding="utf-8")
            res = audit.scan_findings(fake_root)
            self.assertEqual(res, [])


if __name__ == "__main__":
    unittest.main()
