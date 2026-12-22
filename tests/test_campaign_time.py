import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CampaignTimeTests(unittest.TestCase):
    def test_coverage(self):
        f = json.loads((ROOT / "tests/fixtures/campaign-time.json").read_text())
        self.assertEqual(len(f["rows"]), 30)
        self.assertEqual({r["map"] for r in f["rows"]}, {1, 7, 9})
        for r in f["rows"]:
            self.assertEqual(r["after"]["campaign_counter"], 0)
            self.assertEqual(r["hits"]["10BD4"], 0)
            self.assertEqual(r["hits"]["2D9E"], int(r["kind"] == "arrival"))
            if r["kind"] == "world":
                n = r["steps"]
                self.assertEqual(r["after"]["time"], n)
                self.assertEqual(r["hits"]["42D4"], (n + 1) // 2)
                for k in ["42BB", "96CD", "D3E5", "1E7EA", "9BF9"]:
                    self.assertEqual(r["hits"][k], n)
            elif r["steps"] is None:
                self.assertEqual(r["after"]["time"], 10005)
                self.assertEqual(r["hits"]["42D4"], 3)
            else:
                away = r["steps"]
                self.assertEqual(r["after"]["time"], 10000 + (0 if away == 0 else max(2048, away)))
                self.assertEqual(r["hits"]["42BB"], 0 if away == 0 else 2048)
                self.assertEqual(r["after"]["budget"], (max(0, away) - (2048 if away else 0)) & 0xFFFFFFFF)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_campaign_time as a

        game = Path(os.environ["NORTHWIND_GAME"])
        self.assertEqual(
            a.generate(game), json.loads((ROOT / "tests/fixtures/campaign-time.json").read_text())
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_campaign_time as a

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = a.generate(game, short=True)
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = a.generate(game, mutation=mutation, short=True)
                self.assertEqual(len(changed["rows"]), 10)
                self.assertNotEqual(changed, expected)
