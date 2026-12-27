import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PART = 1200  # the whole run of 15000 updates takes minutes; the tool writes it


class WorldSoundsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/world-sounds.json").read_text())
        self.rows = {r["map"]: r for r in self.fixture["rows"]}

    def test_coverage(self):
        self.assertEqual(list(self.rows), list(range(1, 11)))
        for row in self.rows.values():
            parts = self.fixture["updates"] // self.fixture["digest_every"]
            self.assertEqual((len(row["streams"]), len(row["records"])), (parts, parts))
            self.assertTrue(row["sounds"] or row["map"] == 10)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_world_sounds as v

        for mission, row in self.rows.items():
            with self.subTest(map=mission):
                got = v.summary(*v.trace(Path(os.environ["NORTHWIND_GAME"]), mission, PART), PART)
                for key in ("streams", "records"):
                    self.assertEqual(got[key], row[key][: PART // self.fixture["digest_every"]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_world_sounds as v

        for mutation, mission, updates in zip(v.MUTATIONS, (2, 2, 3), (300, 300, 4680)):
            with self.subTest(mutation=mutation):
                got = v.summary(*v.trace(Path(os.environ["NORTHWIND_GAME"]), mission, updates, mutation), updates)
                self.assertNotEqual(got["streams"], self.rows[mission]["streams"][: len(got["streams"])])


if __name__ == "__main__":
    unittest.main()
