import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
FIXTURES = ROOT / "tests/fixtures"
ROWS = json.loads((FIXTURES / "campaign-frames.json").read_text())


class CampaignFrameTests(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual([r["map"] for r in ROWS], [*range(2, 11), 21, 22])
        floors = json.loads((FIXTURES / "campaign-frame-floors.json").read_text())
        self.assertEqual(set(floors), {str(r["map"]) for r in ROWS})
        for r in ROWS:
            with self.subTest(mission=r["map"]):
                self.assertEqual(r["episode"], "demo.epi" if r["map"] > 10 else "game.epi")
                self.assertEqual(r["loaded"]["fog"], hashlib.sha256(b"\xff" * r["width"]**2).hexdigest())
                self.assertEqual(r["loaded"]["rng"], [1, 1, 0])
                self.assertEqual([f["time"] for f in r["frames"]], list(range(2, 601, 2)))
                for f in r["frames"]:
                    self.assertEqual(len(bytes.fromhex(f["fog"])), 32)
                    self.assertEqual(len(bytes(f["rng"])), 3)
                minimum = floors[str(r["map"])]
                self.assertEqual(len(minimum), 4)
                self.assertTrue(all(0 <= n <= 300 for n in minimum))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_native(self):
        from campaign_frame_trace import capture

        for row in ROWS:
            with self.subTest(mission=row["map"]):
                self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"]), row["map"]), row)
