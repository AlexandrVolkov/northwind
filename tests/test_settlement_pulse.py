import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
DATA = json.loads((ROOT / "tests/fixtures/settlement-pulse.json").read_text())


class SettlementPulseTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(len(DATA["pulses"]), 90)
        for r in DATA["pulses"]:
            blocked = r["other"] > 1999 and not r["flag"] and r["relation"] in (1, 2, 4)
            growth = 156 if not r["tick"] and r["value"] >= 25000 and not blocked else 0
            value = (r["counter"] + growth) & 0xFFFFFFFF
            draw = not r["tick"] and 10000 < value < 0x80000000
            hit = draw and not (r["random"] & 63)
            self.assertEqual(
                (r["result"], r["draws"], r["calls"]), (0 if hit else value, int(draw), [0] if hit else []), r
            )

    def test_success(self):
        self.assertEqual(len(DATA["transfers"]), 2)
        for i, r in enumerate(DATA["transfers"]):
            self.assertEqual(r["message"], [15, 3])
            self.assertEqual(r["character"], 5)
            self.assertEqual(r["recipient_population"], 2000)
            self.assertEqual(r["after"], [[50, 101, 152, 3], [1050, 1101, 1152, 53]])
            self.assertEqual(r["moves"], [3] * (5 * i))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_native(self):
        from settlement_pulse import capture, transfer

        game = Path(os.environ["NORTHWIND_GAME"])
        self.assertEqual(DATA["pulses"], capture(game))
        self.assertEqual(DATA["transfers"], [transfer(game, v) for v in (0, 10000)])
