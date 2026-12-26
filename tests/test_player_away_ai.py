import json
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class PlayerAwayAiTests(unittest.TestCase):
    def test_coverage(self):
        f = json.loads((ROOT / "tests/fixtures/player-away-ai.json").read_text())
        self.assertEqual(len(f["rows"]), 6)
        clock = lambda stage: struct.unpack_from("<I", bytes.fromhex(stage["ai"]), 1)[0]
        for row in f["rows"]:
            self.assertEqual(row["steps"], 2048)
            self.assertEqual(clock(row["after_world"]) - clock(row["assigned"]), 2048)
            self.assertEqual(row["calls"]["1E832"], 64)
            self.assertTrue(all(n == 2048 for a, n in row["calls"].items() if a != "1E832"))
            self.assertFalse(any(o["army"] == 2 and o["template"] == 20 for o in row["before"]["objects"]))
            self.assertEqual(bytes.fromhex(row["assigned"]["participant"])[22], row["character"])
            self.assertEqual(bytes.fromhex(row["restored"]["participant"])[22], 0)
            self.assertEqual(row["before"]["rng"], row["assigned"]["rng"])
            self.assertEqual(row["after_world"]["rng"], row["restored"]["rng"])
        for player in range(3):
            a, b = [r for r in f["rows"] if r["player"] == player]
            self.assertLess(len(a["blocks"]), len(b["blocks"]))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_player_away_ai as a

        self.assertEqual(
            a.generate(Path(os.environ["NORTHWIND_GAME"])),
            json.loads((ROOT / "tests/fixtures/player-away-ai.json").read_text()),
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_player_away_ai as a

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = a.generate(game, short=True)
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = a.generate(game, mutation=mutation, short=True)
                self.assertEqual(len(changed["rows"]), 1)
                self.assertNotEqual(changed, expected)
