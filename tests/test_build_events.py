import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class BuildEventsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/build-events.json").read_text())

    def test_coverage(self):
        self.assertEqual([r["seed"] for r in self.fixture["rows"]], [0, 1, 255])
        for row in self.fixture["rows"]:
            self.assertEqual(len(row["rng"]), self.fixture["updates"] * 6)
            self.assertEqual(len(row["digests"]), self.fixture["updates"] // self.fixture["digest_every"])
            self.assertEqual(len(row["trees"]), len(row["digests"]))

    def test_buildings_close_their_item_when_laid(self):
        for row in self.fixture["rows"]:
            built = [e for e in row["events"] if e[2] == 1]
            self.assertEqual({e[4] for e in built}, {"B1C2"})
            self.assertEqual({e[1] for e in built}, {3})
        first = self.fixture["rows"][0]["events"]
        self.assertIn([63, 3, 1, 15, "B1C2"], first)  # the factory
        self.assertIn([303, 3, 1, 12, "B1C2"], first)  # the laboratory it opens

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_build_events as v

        self.assertEqual(v.generate(Path(os.environ["NORTHWIND_GAME"])), self.fixture)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_build_events as v

        expected = self.fixture["rows"][0]
        for mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = v.trace(Path(os.environ["NORTHWIND_GAME"]), 0, updates=360, mutation=mutation)
                self.assertEqual(changed["rng"][: 315 * 6], expected["rng"][: 315 * 6])
                self.assertNotEqual(changed["rng"], expected["rng"][: 360 * 6])


if __name__ == "__main__":
    unittest.main()
