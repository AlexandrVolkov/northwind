import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class HermitThingsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/hermit-things.json").read_text())
        self.rows = {(r["scene"], r["map"]): r for r in self.fixture["rows"]}

    def test_coverage(self):
        self.assertEqual([m for s, m in self.rows if s == "death"], [1, 2, 4, 5, 6, 7, 8, 9])
        self.assertEqual([m for s, m in self.rows if s != "death"], [1, 7, 9] * 2)
        for row in self.rows.values():
            self.assertEqual(len(row["rng"]), row["steps"] * 6)
            self.assertEqual(len(row["digests"]), row["steps"] // self.fixture["digest_every"])

    def test_the_dead_drop_everything(self):
        for (scene, _), row in self.rows.items():
            if scene == "death":
                held = [b for b in bytes.fromhex(row["loaded"][row["slot"]]) if b]
                self.assertTrue(held)
                self.assertGreaterEqual(len(row["fallen"]), len(held))
                self.assertFalse(any(bytes.fromhex(row["items"][row["slot"]])))

    def test_the_way_opens(self):
        for (scene, _), row in self.rows.items():
            if scene != "death":
                trap, page = (int.from_bytes(bytes.fromhex(row["masks"][-1][1])[i : i + 4], "little") for i in (0, 4))
                self.assertFalse(trap >> row["owner"] & 1)
                self.assertTrue(page >> row["owner"] & 1)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_hermit_things as v

        self.assertEqual(json.loads(json.dumps(v.generate(Path(os.environ["NORTHWIND_GAME"])))), self.fixture)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_hermit_things as v

        for scene, mission, mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed, expected = v.trace(Path(os.environ["NORTHWIND_GAME"]), scene, mission, mutation), self.rows[scene, mission]
                self.assertEqual(changed["digests"][0], expected["digests"][0])
                self.assertNotEqual(changed["fallen"] if scene == "death" else changed["masks"], expected["fallen"] if scene == "death" else expected["masks"])


if __name__ == "__main__":
    unittest.main()
