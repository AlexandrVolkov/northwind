import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CampaignRevisitTests(unittest.TestCase):
    def test_persistent_three_map_contract(self):
        f = json.loads((ROOT / "tests/fixtures/campaign-revisit.json").read_text())
        self.assertEqual(len(f["rows"]), 18)
        for player in range(3):
            rows = [r for r in f["rows"] if r["player"] == player]
            self.assertEqual([r["case"]["map"] for r in rows], [1, 2, 3, 1, 2, 3])
            self.assertEqual(len({r["key"] for r in rows}), 3)
            for initial, restored in zip(rows[:3], rows[3:]):
                self.assertNotEqual(initial["before"], initial["after"])
                self.assertEqual(restored["before"], initial["after"])
                self.assertEqual(restored["after"], restored["before"])
                self.assertEqual(initial["blocks"], restored["blocks"])
                self.assertEqual(initial["region"], restored["region"])
                self.assertEqual(restored["open"], 0)
            self.assertEqual(len({r["save"] for r in rows[2:]}), 1)

    def test_scene_report(self):
        import campaign_revisit_report as report

        native = json.loads((ROOT / "tests/fixtures/campaign-revisit.json").read_text())
        scene = json.loads((ROOT / "tests/fixtures/campaign-revisit-scene.json").read_text())
        self.assertEqual(len(scene["rows"]), 18)
        self.assertEqual({r["hero"] for r in scene["rows"]}, {"Олег", "Игорь", "Эйрик"})
        self.assertEqual(sum(r["visited"] for r in scene["rows"]), 12)
        self.assertEqual(report.render(native, scene), (ROOT / "docs/campaign-revisit.md").read_text())

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import verify_campaign_revisit as a

        game = Path(os.environ["NORTHWIND_GAME"])
        f = json.loads((ROOT / "tests/fixtures/campaign-revisit.json").read_text())
        self.assertEqual(a.generate(game), f)
        reference = [r for r in f["rows"] if r["player"] == 0]
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = a.generate(game, mutation, players=(0,))["rows"]
                self.assertNotEqual(changed, reference)
