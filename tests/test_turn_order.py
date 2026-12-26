import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class TurnOrderTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT / "tests/fixtures/turn-order.json").read_text())["rows"]
        self.roles = json.loads((ROOT / "data/campaign_map_roles.json").read_text())["maps"]

    def test_the_walk_goes_by_the_numbers(self):
        self.assertEqual([r["map"] for r in self.rows], list(range(1, 11)))
        for row in self.rows:
            turns = [t[:2] for t in row["turns"]]
            self.assertEqual(turns, sorted(turns))

    def test_a_settlement_without_objects_thinks_and_collapses(self):
        for row in self.rows:
            slots = next(m for m in self.roles if m["map"] == row["map"])["slots"]
            empty = [
                s["slot"]
                for s in slots
                if not s["object_count"] and s["kind"] == "поселение" and s["slot"] != row["player"]
            ]
            self.assertTrue(empty)
            marks = {m["step"]: m["slots"] for m in row["marks"]}
            for p in empty:
                self.assertTrue(any(t[1] == p and t[0] < 256 for t in row["turns"]), (row["map"], p))
                self.assertEqual(marks[128][p]["flags"][1:4:2], [255, 1])
                self.assertEqual(marks[512][p]["flags"], [3, 0, 0, 0, 0])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_turn_order as v

        game = Path(os.environ["NORTHWIND_GAME"])
        self.assertEqual(v.generate(game), json.loads((ROOT / "tests/fixtures/turn-order.json").read_text()))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_turn_order as v

        game = Path(os.environ["NORTHWIND_GAME"])
        for number, *mutation in v.MUTATIONS:
            with self.subTest(map=number, mutation=mutation):
                changed, expected = v.trace(game, number, 256, mutation), v.trace(game, number, 256)
                self.assertTrue(changed != expected)


if __name__ == "__main__":
    unittest.main()
