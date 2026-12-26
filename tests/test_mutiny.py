import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class MutinyTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT / "tests/fixtures/mutiny.json").read_text())["rows"]
        self.happened = [r for r in self.rows if any(m[1] == 15 for m in r["messages"])]

    def test_an_empty_settlement_takes_half_of_the_stores(self):
        self.assertEqual({r["map"] for r in self.rows} - {r["map"] for r in self.happened}, {5})
        for row in self.happened:
            to = next(m[3] for m in row["messages"] if m[1] == 15)
            before, after = row["before"]["slots"], row["after"]["slots"]
            half = [v // 2 for v in before[row["rebel"]]["stores"]]
            self.assertEqual(after[row["rebel"]]["stores"], half)
            self.assertEqual(after[to]["stores"], [v + n for v, n in zip(half, (1000, 1000, 1000, 50))])
            self.assertEqual((to >= 3, before[to]["strength"] < 2000, after[to]["strength"]), (True, True, 2000))
            self.assertEqual((after[row["rebel"]]["relations"][to], after[to]["relations"][row["rebel"]]), (2, 2))

    def test_the_beasts_have_no_castle(self):
        for row in self.rows:
            if row["map"] == 5:
                self.assertEqual(row["after"]["slots"][row["rebel"]]["discontent"], 0)
                self.assertEqual(
                    [s["stores"] for s in row["before"]["slots"]], [s["stores"] for s in row["after"]["slots"]]
                )

    def test_the_leader_stays(self):
        for row in self.happened:
            to = next(m[3] for m in row["messages"] if m[1] == 15)
            self.assertFalse([o for o in row["after"]["slots"][to]["objects"] if o[1:3] == [2, 20]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_mutiny as v

        game = Path(os.environ["NORTHWIND_GAME"])
        self.assertEqual(v.generate(game), json.loads((ROOT / "tests/fixtures/mutiny.json").read_text()))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_mutiny as v

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = v.trace(game, 2, True, tail=0)
        for mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                self.assertTrue(v.trace(game, 2, True, mutation, 0)["after"] != expected["after"])


if __name__ == "__main__":
    unittest.main()
