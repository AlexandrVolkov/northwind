import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CampaignMapInputTests(unittest.TestCase):
    def test_sequence_contract(self):
        f = json.loads((ROOT / "tests/fixtures/campaign-map-input.json").read_text())
        self.assertEqual(len(f["rows"]), 6)
        self.assertEqual(sum(len(r["frames"]) for r in f["rows"]), 96)
        for row in f["rows"]:
            self.assertEqual(row["frames"][1]["selected"], -1)  # right alone doesn't open
            self.assertEqual(row["frames"][4]["selected"], -1)  # outside closes selected window
            self.assertEqual(
                row["frames"][4]["open"], [True, True, False, False] if row["overlap"] else [False] * 4
            )
            self.assertEqual(row["frames"][5]["selected"], -1)  # exact left edge is outside
            if row["overlap"]:
                self.assertEqual(row["frames"][2]["selected"], 2)
                self.assertEqual(row["frames"][2]["open"], [True, True, True, False])
            else:
                self.assertEqual(row["frames"][2]["selected"], row["index"])

    def test_ui_report(self):
        import campaign_map_actions_report as report
        native=json.loads((ROOT/'tests/fixtures/campaign-map-input.json').read_text())
        ui=json.loads((ROOT/'tests/fixtures/campaign-map-ui.json').read_text())
        self.assertEqual(len(ui['rows']),9)
        for row in ui['rows']:
            self.assertEqual(row['match'],row['expected']==row['actual'])
            self.assertTrue(row['match'],row['action'])
        self.assertEqual(report.render(native,ui),(ROOT/'docs/campaign-map-actions.md').read_text())

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import verify_campaign_map_input as a

        game = Path(os.environ["NORTHWIND_GAME"])
        f = json.loads((ROOT / "tests/fixtures/campaign-map-input.json").read_text())
        self.assertEqual(a.generate(game), f)
        for m in a.MUTATIONS:
            with self.subTest(mutation=m):
                self.assertNotEqual(a.generate(game, m), f)
