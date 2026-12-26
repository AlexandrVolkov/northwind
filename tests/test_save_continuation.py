import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROWS = json.loads((ROOT / "tests/fixtures/save-continuation.json").read_text())


class SaveContinuationTests(unittest.TestCase):
    def test_writer_and_reader(self):
        self.assertEqual(
            [(r["map"], r["steps"]) for r in ROWS], [(m, n) for m in (1, 5, 9) for n in (600, 601)]
        )
        for r in ROWS:
            before, after = r["direct"], r["loaded"]
            self.assertTrue(r["activity"])
            self.assertEqual(before["clock"], before["fs10"])
            self.assertEqual(after["fs10"], 0)
            self.assertEqual(after["phase"], 1)
            self.assertEqual(before["phase"], 1 + r["steps"] % 2)
            self.assertEqual(after["effectEnd"], 0x8000 - 0x21)
            for key in (
                "participants",
                "fog",
                "cells",
                "planes",
                "pool",
                "routes",
                "extra",
                "settlements",
                "rng",
                "clock",
            ):
                self.assertEqual(before[key], after[key], (r["map"], key))

    def test_controlled_continuations(self):
        for r in ROWS:
            end = r["directEnd"]
            self.assertEqual(end, r["bothEnd"])
            self.assertEqual(end == r["mirrorEnd"], r["steps"] % 2 == 0)
            self.assertNotEqual(end["pool"], r["loadedEnd"]["pool"])
            self.assertNotEqual(end["pool"], r["repairedEnd"]["pool"])
            self.assertEqual((end["clock"] - r["direct"]["clock"]) % 256, 300 % 256)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_unicorn(self):
        from save_continuation import capture

        for r in ROWS:
            self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"]), r["map"], r["steps"]), r)

    def test_prior_clock(self):
        rows = json.loads((ROOT / "tests/fixtures/save-prior-clock.json").read_text())
        for tick, cases in zip((44, 45), rows, strict=True):
            self.assertEqual([c["previous"] for c in cases], [0, 44, 45, 255])
            for c in cases:
                self.assertEqual(c["fs10"], c["previous"])
                self.assertEqual(c["clock"], tick)
                self.assertEqual(c["phase"], 1)
                self.assertEqual(not c["differences"], tick == 44 and c["previous"] == 44)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_prior_unicorn(self):
        from save_continuation import capture

        rows = json.loads((ROOT / "tests/fixtures/save-prior-clock.json").read_text())
        for steps, cases in zip((600, 601), rows, strict=True):
            result = capture(Path(os.environ["NORTHWIND_GAME"]), 1, steps, prior_ticks=(0, 44, 45, 255))
            self.assertEqual(result["prior"], cases)
