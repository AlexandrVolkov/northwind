import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CampaignEndingsTests(unittest.TestCase):
    def test_contract_coverage(self):
        f = json.loads((ROOT / "tests/fixtures/campaign-endings.json").read_text())
        self.assertEqual([len(f[k]) for k in ["regions", "leaders", "exits"]], [135, 216, 144])
        for key in ["regions", "leaders", "exits"]:
            self.assertEqual({r["player"] for r in f[key]}, {0, 1, 2})
        # Losing settlements is not defeat while the leader is alive, including signed HP's positive edge.
        for row in f["leaders"]:
            if row["hp"] in [1, 127]:
                self.assertTrue(all(e == [True, row["timer"], 0, False] for e in row["frames"]))
        for row in f["regions"]:
            p = row["profile"]
            if p in [
                "seven",
                "eight",
                "allied3",
                "allied4",
                "settled",
                "self",
                "enemy1999",
                "prior2",
                "prior3",
            ]:
                self.assertEqual(row["state"], 3)
            if p in ["six", "enemy", "neutral5", "third2000", "thirdAbsent", "war"]:
                self.assertEqual(row["state"], 0)
        for row in f["exits"]:
            self.assertEqual(row["state"], 3 if row["phase"] % 64 == 0 and row["area"] else row["prior"])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import verify_campaign_endings as a

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = json.loads((ROOT / "tests/fixtures/campaign-endings.json").read_text())
        self.assertEqual(a.generate(game), expected)
        for m in a.MUTATIONS:
            with self.subTest(mutation=m):
                changed = a.generate(game, m)
                self.assertTrue(any(changed[k] != expected[k] for k in ["regions", "leaders", "exits"]))
