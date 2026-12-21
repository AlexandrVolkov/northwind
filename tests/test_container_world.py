import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PROFILES = [("container-world", 7, 0), ("container-world-wrap", 0, 255), ("container-world-delayed", 63, 17)]


class ContainerWorldTests(unittest.TestCase):
    def test_profile_coverage(self):
        for name, damage, seed in PROFILES:
            f = json.loads((ROOT / f"tests/fixtures/{name}.json").read_text())
            self.assertEqual((f["damage"], f["seed"]), (damage, seed))
            self.assertEqual(len(f["frames"]), 300)
            self.assertEqual(f["hits"]["A758"], 1)
            self.assertEqual(f["hits"]["98CC"], 1)
            self.assertGreaterEqual(f["hits"]["D895"], 6)
            self.assertEqual(f["frames"][-1]["jug_hp"], 250)
            self.assertEqual((f["frames"][-1]["end0"], f["frames"][-1]["end1"]), (64, 65587))
            self.assertEqual(sum(r["trace"].count(0xA758) for r in f["frames"]), 1)
            self.assertEqual(sum(r["trace"].count(0xD895) for r in f["frames"]), f["hits"]["D895"])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import make_container_world_oracle as a

        game = Path(os.environ["NORTHWIND_GAME"])
        for name, damage, seed in PROFILES:
            self.assertEqual(
                a.generate(game, damage, seed), json.loads((ROOT / f"tests/fixtures/{name}.json").read_text())
            )
        expected = a.generate(game)
        for m in a.MUTATIONS:
            with self.subTest(mutation=m):
                changed = a.generate(game, mutation=m)
                self.assertTrue(
                    any(
                        x["sha256"] != y["sha256"] or x["trace"] != y["trace"]
                        for x, y in zip(expected["frames"], changed["frames"])
                    )
                )
