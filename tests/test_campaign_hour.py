import json
from pathlib import Path
import unittest


class CampaignHourTests(unittest.TestCase):
    def test_reference_shape(self):
        path = Path(__file__).parent / "fixtures" / "campaign-hour.json"
        data = json.loads(path.read_text())
        self.assertIs(data["sound"], True)
        self.assertEqual(data["digest_every"], 60)
        self.assertEqual([(r["map"], r["owner"]) for r in data["rows"]], [(1, 0), (7, 1), (9, 2)])
        for row in data["rows"]:
            self.assertEqual(row["rich"], [1000, 1000, 1000, 0])
            self.assertEqual(len(bytes.fromhex(row["rng"])), 3 * row["updates"])
            for field in ("stores", "digests"):
                self.assertEqual(len(row[field]), (row["updates"] + 59) // 60)
            self.assertTrue(all(len(store) == 5 for store in row["stores"]))
            self.assertTrue(all(len(bytes.fromhex(h)) == 8 for h in row["digests"]))

    def test_confirmed_attack_reference(self):
        data = json.loads((Path(__file__).parent / "fixtures" / "campaign-hour-strike.json").read_text())
        row, = data["rows"]
        self.assertTrue(data["sound"])
        self.assertEqual((row["map"], row["owner"], row["enemy"]), (1, 0, 3))
        self.assertEqual(row["orders"][-2:], [[7749, "war", 3], [7750, "strike", 255, 197442]])
        self.assertEqual(row["updates"], 7860)
        self.assertEqual(len(bytes.fromhex(row["rng"])), 7860 * 3)
        self.assertEqual(len(row["digests"]), 131)
        self.assertEqual(len(row["stores"]), 131)
