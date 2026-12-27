import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PART = 1200  # the whole run of 15000 updates takes minutes; the tool writes it


class AiMapsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/ai-maps.json").read_text())
        self.rows = {r["map"]: r for r in self.fixture["rows"]}

    def test_coverage(self):
        self.assertEqual(list(self.rows), list(range(2, 10)))
        for row in self.rows.values():
            self.assertEqual(len(row["rng"]), self.fixture["updates"] * 6)
            self.assertEqual(len(row["digests"]), self.fixture["updates"] // self.fixture["digest_every"])

    def test_the_horde_builds(self):
        self.assertTrue([b for b in self.rows[3]["laid"] if b[2] == 1])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_ai_maps as v

        for mission, row in self.rows.items():
            with self.subTest(map=mission):
                got = v.trace(Path(os.environ["NORTHWIND_GAME"]), mission, PART)
                self.assertEqual(got["rng"], row["rng"][: PART * 6])
                self.assertEqual(got["digests"], row["digests"][: PART // self.fixture["digest_every"]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_ai_maps as v

        for mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                got = v.trace(Path(os.environ["NORTHWIND_GAME"]), 2, 300, mutation)
                self.assertNotEqual(got["digests"], self.rows[2]["digests"][: len(got["digests"])])


if __name__ == "__main__":
    unittest.main()
