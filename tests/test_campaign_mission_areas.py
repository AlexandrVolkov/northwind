"""G50 tests: offline-derivable campaign loader memory areas across all 12 SCENA_XX.SCN maps."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import campaign_mission_areas as g50  # noqa: E402


class CampaignMissionAreasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(g50.FIXTURE_PATH.read_text(encoding="utf-8"))
        cls.doc = g50.DOC_PATH.read_text(encoding="utf-8")

    def test_invariants_and_report_freshness(self) -> None:
        self.assertEqual(len(self.fixture["static_and_export_areas"]), 15)
        self.assertEqual(len(self.fixture["missions"]), 12)
        self.assertEqual(self.fixture["g27_comparison"]["g27_total_regions"], 22)
        self.assertIn("## Что сделать Claude", self.doc)

        for a in self.fixture["static_and_export_areas"]:
            self.assertIn(f"`{a['range']}`", self.doc)
            self.assertIn(f"`{a['sha256'][:16]}`", self.doc)
            if a["matches_export_or_constant"] is not None:
                self.assertTrue(a["matches_export_or_constant"])

        scn_names = [m["scn_file"] for m in self.fixture["missions"]]
        self.assertIn("SCENA_05.SCN", scn_names)
        scn5 = next(m for m in self.fixture["missions"] if m["scn_file"] == "SCENA_05.SCN")
        self.assertEqual(scn5["slot_count"], 9)
        self.assertEqual(scn5["neutral_slot"], 8)
        for m in self.fixture["missions"]:
            self.assertIn(f"`{m['scn_file']}`", self.doc)
            self.assertIn(f"`{m['participant_table_sha256'][:16]}`", self.doc)

    def test_sabotage_corrupted_scn_or_hash_detected(self) -> None:
        bad = json.loads(json.dumps(self.fixture))
        bad["missions"][0]["participant_table_sha256"] = "0" * 64
        self.assertNotEqual(g50.render_markdown(bad), self.doc)

        bad2 = json.loads(json.dumps(self.fixture))
        bad2["static_and_export_areas"][0]["sha256"] = "f" * 64
        self.assertNotEqual(g50.render_markdown(bad2), self.doc)

    def test_live_regeneration_matches_fixture(self) -> None:
        if not (g50.DEFAULT_GAME / "NORWIND.EXE").exists():
            self.skipTest("NORTHWIND_GAME not present")
        live = g50.build_payload(g50.DEFAULT_GAME)
        self.assertEqual(live, self.fixture)


if __name__ == "__main__":
    unittest.main()
