"""G71 tests: campaign exit and victory paths audit freshness and sabotage checks."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_exit_audit as audit  # noqa: E402


class CampaignExitAuditTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_exits_and_third_region_verified(self) -> None:
        exits = audit._exits_on_map10()
        self.assertEqual(len(exits), 2)
        self.assertTrue(all(e["mask_22"] == 7 for e in exits))
        self.assertEqual({(e["cell_x"], e["cell_y"]) for e in exits}, {(32, 38), (18, 18)})
        self.assertEqual(audit._third_region_map(), (2, 0, 3))

        flags = audit._live_checks()
        self.assertTrue(flags["exit_loaded"])
        self.assertTrue(flags["exit_sets_loop3"])
        self.assertTrue(flags["exit_tested_in_fauna"])
        self.assertTrue(flags["regions_110c8_ported"])
        self.assertTrue(flags["local_victory_off"])

    def test_sabotage_detects_missing_exit_or_changed_flag(self) -> None:
        exits = audit._exits_on_map10()
        exits[0]["mask_22"] = 1
        with mock.patch.object(audit, "_exits_on_map10", return_value=exits):
            tampered = audit.render_report()
        self.assertNotEqual(tampered, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
