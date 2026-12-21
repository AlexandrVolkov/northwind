import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CampaignStartTests(unittest.TestCase):
    def test_original_start_contract(self):
        f = json.loads((ROOT / "tests/fixtures/campaign-start-oracle.json").read_text())
        self.assertEqual([r["original"]["map"] for r in f["rows"]], [1, 7, 9])
        self.assertEqual([r["original"]["place"] for r in f["rows"]], [[0, 0], [0, 2], [2, 2]])
        self.assertEqual(
            [len(r["original"]["participants"][i]["objects"]) for i, r in enumerate(f["rows"])], [7, 8, 5]
        )
        for player, row in enumerate(f["rows"]):
            part = row["original"]["participants"][player]
            self.assertEqual(part["stores"], [1000, 1000, 1000])
            self.assertEqual(sum(o["army"] == 2 and o["template"] == 20 for o in part["objects"]), 1)
            self.assertEqual(sum(o["army"] == 2 and o["template"] == 2 for o in part["objects"]), 1)

    def test_scene_report(self):
        import campaign_start_report as report
        native=json.loads((ROOT/'tests/fixtures/campaign-start-oracle.json').read_text())
        scene=json.loads((ROOT/'tests/fixtures/campaign-start-scene.json').read_text())
        self.assertEqual(len(scene['rows']),3)
        self.assertEqual([r['hero'] for r in scene['rows']],[r['hero'] for r in native['rows']])
        for row in scene['rows']:
            self.assertEqual(row['stores'],row['participantStores'])
        self.assertEqual(report.render(native,scene),(ROOT/'docs/campaign-start.md').read_text())

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import campaign_start_oracle as a

        game = Path(os.environ["NORTHWIND_GAME"])
        f = json.loads((ROOT / "tests/fixtures/campaign-start-oracle.json").read_text())
        self.assertEqual(a.generate(game), f)
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = a.generate(game, mutation)
                self.assertTrue(
                    any(x["original"] != y["original"] for x, y in zip(f["rows"], changed["rows"]))
                )
        epi = (game / "GAME.EPI").read_bytes()
        self.assertEqual(
            [epi[6 + 22 * p : 6 + 22 * p + 20].split(b"\xff", 1)[0].decode("cp866") for p in range(3)],
            a.NAMES,
        )
