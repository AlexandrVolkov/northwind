import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class HermitTurnTests(unittest.TestCase):
    def test_coverage(self):
        f = json.loads((ROOT / "tests/fixtures/hermit-turn.json").read_text())
        self.assertEqual([(b["slot"], b["garrison"]) for b in f["blocks"]], [(6, 3), (7, 5)])
        self.assertEqual(len(f["rows"]), 640)
        for slot, turn, busy, *_, orders, _ in f["rows"]:
            if slot == 6:
                # Miron walks at every 1024th turn; busy on his land, he is passed over
                self.assertEqual(len(orders), int(turn & 0x3FF == 0 and not busy))
            elif turn & 0x7FF:
                self.assertEqual(orders, [])
        self.assertTrue(any(r[6] for r in f["rows"] if r[0] == 7))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_hermit_turn as a

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = json.loads((ROOT / "tests/fixtures/hermit-turn.json").read_text())
        self.assertEqual(a.generate(game), expected)
        # Each damage returns normally and changes only the branch it lies in: its slot and turns, the changed rows, the orders gained or lost.
        effects = []
        for mutation in a.MUTATIONS:
            broken = a.generate(game, mutation)
            self.assertEqual(broken["blocks"], expected["blocks"])
            pairs = [(x, y) for x, y in zip(expected["rows"], broken["rows"], strict=True) if x != y]
            self.assertTrue(all(x[:6] == y[:6] for x, y in pairs))
            effects.append(
                (
                    {(x[0], x[1]) for x, _ in pairs},
                    len(pairs),
                    sum(len(y[6]) for _, y in pairs) - sum(len(x[6]) for x, _ in pairs),
                )
            )
        walk, often, idle = effects
        # 20CB7: the order of the hermit is 58h in place of 48h, on every turn he walks
        self.assertEqual(walk, ({(6, 1024), (6, 2048)}, 128, 0))
        # 20D84: a beast in four walks in place of one in eight
        self.assertEqual(often[:2], ({(7, 2048)}, 128))
        self.assertGreater(often[2], 0)
        # 20D9B: the beasts at rest are passed over, nobody of them walks
        self.assertEqual(idle[:2], ({(7, 2048)}, 124))
        self.assertLess(idle[2], 0)


if __name__ == "__main__":
    unittest.main()
