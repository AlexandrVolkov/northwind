import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class SiegeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/siege.json").read_text())

    def test_coverage(self):
        self.assertEqual([(r["scene"], r["map"]) for r in self.fixture["rows"]], [(s, m) for s in ("idle", "gate", "fall", "storm") for m in (2, 7, 9)])
        for row in self.fixture["rows"]:
            self.assertEqual(len(row["rng"]), row["steps"] * 6)
            self.assertEqual(len(row["digests"]), row["steps"] // self.fixture["digest_every"])

    def test_the_tower_falls(self):
        for row in self.fixture["rows"]:
            if row["scene"] == "fall":
                self.assertTrue(row["events"])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_siege as v

        self.assertEqual(v.generate(Path(os.environ["NORTHWIND_GAME"])), self.fixture)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_siege as v

        rows = {(r["scene"], r["map"]): r for r in self.fixture["rows"]}
        for scene, mission, steps, mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                expected = rows[scene, mission]
                changed = v.trace(Path(os.environ["NORTHWIND_GAME"]), mission, scene, steps, mutation)
                self.assertEqual(changed["digests"][0], expected["digests"][0])
                self.assertNotEqual(changed["digests"], expected["digests"][: steps // v.DIGEST_EVERY])


if __name__ == "__main__":
    unittest.main()
