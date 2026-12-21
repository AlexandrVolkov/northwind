"""G58 tests: verify G50 campaign areas match unpatched LE:1 execution in Unicorn."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import verify_campaign_mission_areas as g58  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class CampaignMissionAreasUnicornTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g58.build_report(GAME_DIR)
        self.assertEqual(g58.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g58.DEFAULT_DOC.read_text(encoding="utf-8"), g58.render_markdown(report))
        self.assertEqual(report["missions_total"], 12)
        self.assertEqual(report["exact_matches"], 12)
        self.assertEqual(report["mismatches"], 0)
        self.assertTrue(report["wind_g50_matches"])
        self.assertIn("## Что сделать Claude", g58.DEFAULT_DOC.read_text(encoding="utf-8"))

    def test_sabotage_skip_26c6_breaks_all_12_missions(self) -> None:
        sabotaged = g58.build_report(GAME_DIR, force_skip_26c6=True)
        self.assertEqual(sabotaged["exact_matches"], 0)
        self.assertEqual(sabotaged["mismatches"], 12)


if __name__ == "__main__":
    unittest.main()
