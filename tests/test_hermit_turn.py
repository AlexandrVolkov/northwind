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
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                self.assertNotEqual(a.generate(game, mutation)["rows"], expected["rows"])


if __name__ == "__main__":
    unittest.main()
