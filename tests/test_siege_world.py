import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROWS = json.loads((ROOT / "tests/fixtures/siege-world.json").read_text())


class SiegeWorldTests(unittest.TestCase):
    def test_lifetimes(self):
        self.assertEqual([r["map"] for r in ROWS], [2, 7, 9])
        for r in ROWS:
            self.assertEqual(r["relations"], [2, 2])
            self.assertEqual(len(r["frames"]), 30)
            self.assertEqual([a["k"] for a in r["actors"]], [2, 14, 13, 0, 0, 1, 1, 16])
            self.assertEqual(len(set(a["ref"] for a in r["actors"])), 8)
            for step, frame in enumerate(r["frames"], 1):
                for raw, end in zip(frame, r["detached"], strict=True):
                    self.assertEqual(raw is None, end is not None and end <= 50 * step)
            for step, i, offset, old, new, pc in r["events"]:
                self.assertTrue(0 < step <= 1500)
                self.assertTrue(r["detached"][i] is None or step <= r["detached"][i])
                self.assertNotEqual(pc, "0xa81e")
                self.assertNotEqual(old, new)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_native(self):
        from siege_world import capture

        for row in ROWS:
            self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"]), row["map"]), row)
