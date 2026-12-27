"""The passes of the screen «От авторов» (tools/verify_credits_play.py): the fixture is that of the original and feels a changed operand."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

MUTATIONS = {"the step of a button (1C67F)": (0x1C67F, b"\xb2\x03", b"\xb2\x04"), "the delay of an arrow (1C7E9)": (0x1C7E9, b"\x80\xfb\x05", b"\x80\xfb\x04"), "the step of the film (1CAA7)": (0x1CAA7, b"\x3c\x05", b"\x3c\x04")}


class CreditsPlay(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/credits-play.json").read_text())

    def test_everything_happens(self):
        rows = [r for c in self.fixture["cases"] for r in c["rows"]]
        self.assertGreater(len(rows), 3000)
        self.assertEqual({r[16] for r in rows}, {0, 1, *range(297, 307)})
        self.assertGreater(sum(r[12] for r in rows), 100)
        self.assertTrue(any(r[7] == 2 for r in rows) and any(r[14] for r in rows))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_credits_play as v

        self.assertEqual(v.generate(Path(os.environ["NORTHWIND_GAME"])), self.fixture)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_credits_play as v
        from analyze_executable import INNER_MZ, read_le_objects

        game = Path(os.environ["NORTHWIND_GAME"])
        le1 = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)[1][0]["payload"]
        for name, (at, old, new) in MUTATIONS.items():
            with self.subTest(name):
                self.assertEqual(bytes(le1[at:at + len(old)]), old)
                self.assertNotEqual(v.generate(game, patch=(at, new))["cases"], self.fixture["cases"])


if __name__ == "__main__":
    unittest.main()
