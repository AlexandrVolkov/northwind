"""C135. Long campaign runs are opt-in, quick checks always validate all ten records."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROWS = json.loads((ROOT / "tests/fixtures/settlement-watch.json").read_text())


class SettlementWatchTests(unittest.TestCase):
    def test_campaign(self):
        self.assertEqual([r["map"] for r in ROWS], list(range(1, 11)))
        self.assertEqual(sum(len(r["attempts"]) for r in ROWS), 2)
        observed = []
        for row in ROWS:
            self.assertEqual((row["steps"], row["checks"]), (40000, 156))
            for clock, ax, recipient in row["transfers"]:
                self.assertEqual(ax & 255, 15)
                self.assertIn([clock, ax >> 8], row["attempts"])
                observed.append((row["map"], clock, ax >> 8, recipient))
        self.assertEqual(observed, [(6, 24574, 3, 5), (8, 17919, 3, 4)])

    @unittest.skipUnless(os.environ.get("C135_LONG") == "1", "400,000 original world steps")
    def test_replay(self):
        from settlement_watch import watch
        for row in ROWS:
            with self.subTest(mission=row["map"]):
                self.assertEqual(watch(Path(os.environ["NORTHWIND_GAME"]), row["map"]), row)
