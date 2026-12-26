import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class StartPhantomTests(unittest.TestCase):
    def test_coverage(self):
        f = json.loads((ROOT / "tests/fixtures/start-phantom.json").read_text())
        self.assertEqual(
            {(r["seed"], r["moving"]) for r in f["rows"]},
            {(s, m) for s in [0, 1, 255] for m in [False, True]},
        )
        for p in f["rows"]:
            self.assertEqual(len(p["frames"]), 300)
            self.assertEqual(len(p["stages"]), 300)
            self.assertEqual(bytes.fromhex(p["loaded"]["raw"])[49], 127)
            self.assertEqual(bytes.fromhex(p["frames"][-1]["raw"])[49], 89)
            self.assertTrue(all(bytes.fromhex(r["raw"])[25] == 60 and r["active"] for r in p["frames"]))
            self.assertEqual(p["frames"][-1]["time"], 600)
            self.assertEqual(len(p["loaded"]["occupancy"]), 21)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_start_phantom as a

        self.assertEqual(
            a.generate(Path(os.environ["NORTHWIND_GAME"])),
            json.loads((ROOT / "tests/fixtures/start-phantom.json").read_text()),
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_start_phantom as a

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = a.generate(game, updates=64, profiles=[(0, False)])
        for mutation in a.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = a.generate(game, updates=64, profiles=[(0, False)], mutation=mutation)
                self.assertEqual(len(changed["rows"][0]["frames"]), 64)
                self.assertNotEqual(changed, expected)
