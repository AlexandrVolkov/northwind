"""G62 tests: campaign blockers audit freshness, live facts, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_blockers_audit as audit  # noqa: E402


class CampaignBlockersAuditTest(unittest.TestCase):
    def test_report_matches_tool_output(self) -> None:
        doc = audit.OUT_DOC
        self.assertTrue(doc.exists(), "docs/campaign-blockers.md must exist")
        self.assertEqual(doc.read_text(encoding="utf-8"), audit.render_report())

    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_live_scenario_matrix_covers_all_12_maps(self) -> None:
        stats = audit._scenario_stats()
        self.assertEqual([s["map"] for s in stats], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22])
        by_map = {s["map"]: s for s in stats}
        self.assertEqual(by_map[5]["slot_count"], 9)
        self.assertEqual(by_map[10]["s0"], 0)
        self.assertEqual(by_map[10]["s3"], 0)
        self.assertFalse(by_map[10]["has_army02"])
        self.assertTrue(by_map[10]["has_exit_obj"])
        self.assertGreater(by_map[7]["s1"], 0)
        self.assertGreater(by_map[9]["s2"], 0)
        heroes = {h["name"]: (h["slot"], h["x"], h["y"], h["map"]) for h in audit._episode_heroes()}
        self.assertEqual(heroes["Олег"], (0, 0, 0, 1))
        self.assertEqual(heroes["Игорь"], (1, 0, 2, 7))
        self.assertEqual(heroes["Эйрик"], (2, 2, 2, 9))

    def test_sabotage_detects_changed_report_and_changed_flag(self) -> None:
        fake_stats = audit._scenario_stats()
        fake_stats[0] = dict(fake_stats[0], s0=999)
        with mock.patch.object(audit, "_scenario_stats", return_value=fake_stats):
            tampered = audit.render_report()
        self.assertNotEqual(tampered, audit.OUT_DOC.read_text(encoding="utf-8"))

        fake_flags = audit._check_live_flags()
        fake_flags["hardcoded_map1"] = False
        blockers = audit.build_blockers(audit._scenario_stats(), audit._episode_heroes(), fake_flags)
        b01 = next(b for b in blockers if b["id"] == "B01")
        self.assertEqual(b01["state"], "снят (проверить)")

    def test_severity_order_and_required_sections(self) -> None:
        blockers = audit.build_blockers(audit._scenario_stats(), audit._episode_heroes(), audit._check_live_flags())
        order = [audit.SEVERITY_ORDER[b["severity"]] for b in blockers]
        self.assertEqual(order, sorted(order))
        text = audit.OUT_DOC.read_text(encoding="utf-8")
        self.assertIn("## Что сделать Claude", text)
        self.assertIn("не пройти", text)
        self.assertIn("неудобно", text)
        self.assertIn("мелочь", text)


if __name__ == "__main__":
    unittest.main()
